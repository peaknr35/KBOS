"""Import planner: decide WHAT to import from a folder tree before anything is read or written.

A drive can hold a million files, almost all of it code that isn't yours (cloned repos, vendored libraries, minified
bundles, saved web pages). The plan keeps what makes the knowledge base useful:

  your notes & documents   .md .txt .rst .pdf .docx — always, in full
  your code                up to `code_budget_per_project` files per project, best first (shallow files, entry points,
                           configs, READMEs-adjacent), the rest counted as "over budget"
  other people's repos     a git remote owned by someone not in `[knowledge] github_owners`, or a folder named like a
                           clone/dump (`*-main`, `*-master`, dump, vendor, third_party…): imported as **reference**,
                           README + docs only, no code
  junk                     minified / hashed bundles, source maps, saved-web-page `*_files` folders, build caches: never
  duplicates               identical files (same size + content hash) are imported once

`plan()` never touches the database; `kbos sync --plan` prints it.
"""

from __future__ import annotations

import hashlib
import os
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

DOC_EXT = {".md", ".markdown", ".txt", ".rst", ".pdf", ".docx"}
JUNK_FILE = re.compile(r"(\.min\.(js|css)$|\.map$|\.bundle\.js$|(^|[.\-_])[0-9a-f]{8,}\.(js|css|mjs)$|^chunk-[\w-]+\.js$|"
                       r"^(vendor|polyfills|runtime|main)\.[0-9a-f]{6,}\.)", re.I)
JUNK_DIRS = {"coverage", ".turbo", ".svelte-kit", ".nuxt", ".parcel-cache", ".expo", "pods", "deriveddata", ".pnpm-store",
             ".yarn", ".gradle", "target", "out", ".output", "storybook-static", "__generated__", ".docusaurus", "bin", "obj"}
CLONE_NAME = re.compile(r"(?i).[-_.](main|master)$")          # a GitHub zip/clone: "repo-main", "repo-master"
EXTERNAL_NAME = re.compile(r"(?i)dump|^vendor(ed)?$|third[-_ ]?party|^external$|^clones?$|^forks?$|^examples?[-_ ]?(external|repos?)$")
ENTRY = re.compile(r"(?i)^(main|index|app|server|cli|__main__|manage|setup|config|settings|routes?|api|schema|models?)\.")
GIT_URL = re.compile(r"url\s*=\s*\S*?github\.com[:/]+([^/\s]+)/", re.I)


@dataclass
class Plan:
    files: list[tuple[Path, str | None]] = field(default_factory=list)   # (file, forced collection or None = auto)
    keep: set[str] = field(default_factory=set)                          # resolved lowercase paths in the plan
    counts: Counter = field(default_factory=Counter)
    external: list[str] = field(default_factory=list)                    # external repo roots found
    per_project: dict = field(default_factory=lambda: defaultdict(Counter))
    duplicates: dict = field(default_factory=dict)                      # left-out copy → the file kept (M75: ICM map)

    def summary(self) -> dict:
        return {"import": len(self.files), **dict(self.counts), "external_repos": len(self.external)}


def _git_owner(d: Path) -> str | None:
    cfg = d / ".git" / "config"
    try:
        m = GIT_URL.search(cfg.read_text(encoding="utf-8", errors="ignore"))
    except OSError:
        return None
    return m.group(1).lower() if m else None


def is_external(d: Path, owners: set[str]) -> bool:
    """Someone else's code: a dump/vendor/clones folder, a GitHub clone or zip ("x-main") that isn't one of YOUR
    workspaces (yours carry a CONTEXT.md — the ICM signature), or a git repo whose remote owner isn't you."""
    owner = _git_owner(d) if (d / ".git").exists() else None
    if owner and owners:
        return owner not in owners
    if EXTERNAL_NAME.search(d.name):
        return True
    return bool(CLONE_NAME.search(d.name)) and not (d / "CONTEXT.md").exists()


def _score(rel: Path, size: int) -> float:
    """Higher = more worth reading: shallow, entry points/configs, moderate size."""
    depth = len(rel.parts) - 1
    s = 100 - 12 * depth
    if ENTRY.match(rel.name):
        s += 25
    if rel.suffix.lower() in (".toml", ".yaml", ".yml", ".sql"):
        s += 10
    if any(x in ("test", "tests", "__tests__", "spec", "fixtures", "migrations") for x in (p.lower() for p in rel.parts[:-1])):
        s -= 30
    if size < 200:
        s -= 20        # near-empty files say little
    return s


def _fingerprint(f: Path, size: int) -> str:
    h = hashlib.sha1(str(size).encode())
    try:
        with open(f, "rb") as fh:
            h.update(fh.read(65536))
    except OSError:
        return f"unreadable:{f}"
    return h.hexdigest()


def _walk(root: Path, ok_ext: set[str], cache: dict | None):
    """os.walk, top-down, yielding (dirpath, dirs, files, n_files, owner) where files = [(name, size)] of candidate
    extensions only. With `cache`, a folder whose modified time is unchanged is not listed again: adding, removing or
    renaming anything inside a folder changes its time, so only changed folders cost a directory read.
    `owner` = the GitHub owner from .git/config, "" when the folder is no git repo."""
    stack = [str(root)]
    while stack:
        dirpath = stack.pop()
        try:
            mtime = os.stat(dirpath).st_mtime_ns
        except OSError:
            continue
        hit = cache.get(dirpath) if cache is not None else None
        if hit and hit[0] == mtime:
            _, dirs, files, n_files, owner = hit
            dirs = list(dirs)
        else:
            dirs, files, n_files, owner = [], [], 0, ""
            try:
                with os.scandir(dirpath) as it:
                    for e in it:
                        try:
                            if e.is_dir(follow_symlinks=False):
                                dirs.append(e.name)
                                continue
                        except OSError:
                            continue
                        n_files += 1
                        if os.path.splitext(e.name)[1].lower() in ok_ext:
                            try:
                                files.append((e.name, e.stat(follow_symlinks=False).st_size))
                            except OSError:
                                pass
            except OSError:
                continue
            if ".git" in dirs:
                owner = _git_owner(Path(dirpath)) or "?"
            if cache is not None:
                cache[dirpath] = [mtime, list(dirs), files, n_files, owner]
        yield dirpath, dirs, files, n_files, owner
        stack.extend(os.path.join(dirpath, d) for d in reversed(dirs))


def _external(here: Path, owner: str, names: set[str], owners: set[str]) -> bool:
    """is_external() from a listing already in hand (no extra disk reads)."""
    if owner and owner != "?" and owners:
        return owner not in owners
    if EXTERNAL_NAME.search(here.name):
        return True
    return bool(CLONE_NAME.search(here.name)) and "CONTEXT.md" not in names


def plan(root: Path, settings, exclude: set[str] | None = None, project_for=None, progress=None,
         cache: dict | None = None) -> Plan:
    """progress(folders_scanned, files_seen) is called about every 2 seconds while walking (big drives take a while).
    cache: folder listings from the last plan of this root (see `_walk`); updated in place."""
    import time
    from . import CODE_EXT, MD_EXT, SKIP_DIRS, indexable
    k = settings.knowledge
    budget = k.code_budget_per_project
    owners = {o.lower() for o in k.github_owners}
    exclude = {e.lower() for e in exclude or set()}
    private = {os.path.normcase(os.path.abspath(settings.data_dir)), os.path.normcase(os.path.abspath(settings.wiki_dir))}
    ok_ext = MD_EXT | CODE_EXT | {".pdf", ".docx"}
    from . import MAX_TEXT_BYTES, SECRET_NAME, SKIP_FILES
    last_tick, n_dirs, n_files = time.time(), 0, 0
    out = Plan()
    code: dict[str, list[tuple[float, Path, str | None]]] = defaultdict(list)
    seen_hash: dict[tuple[int, str], Path] = {}
    by_size: dict[int, list[Path]] = defaultdict(list)
    external_roots: list[str] = []
    fps = cache.setdefault("\0fingerprints", {}) if cache is not None else None

    for dirpath, dirs, files, n_here, owner in _walk(root, ok_ext, cache):
        n_dirs += 1
        n_files += n_here
        if progress and time.time() - last_tick > 2:
            progress(n_dirs, n_files)
            last_tick = time.time()
        here = Path(dirpath)
        keep_dirs = []
        for d in dirs:
            dl = d.lower()
            if dl in SKIP_DIRS or dl in exclude or dl in JUNK_DIRS or d.endswith((".egg-info", "_files")) \
                    or os.path.normcase(os.path.join(dirpath, d)) in private:
                out.counts["skipped_folders"] += 1
                continue
            keep_dirs.append(d)
        dirs[:] = keep_dirs
        ext_root = next((r for r in external_roots if dirpath.lower().startswith(r)), None)
        if ext_root is None and here != root and _external(here, owner, {n for n, _ in files}, owners):
            external_roots.append(str(here).lower())
            out.external.append(str(here))
            ext_root = str(here).lower()
        for n, size in files:
            ext = os.path.splitext(n)[1].lower()
            if JUNK_FILE.search(n):
                out.counts["junk"] += 1
                continue
            nl = n.lower()
            if nl in SKIP_FILES or nl.startswith(".env") or SECRET_NAME.search(nl):
                out.counts["not_indexable"] += 1
                continue
            f = here / n
            if ext not in (".pdf", ".docx") and size > MAX_TEXT_BYTES:
                out.counts["not_indexable"] += 1
                continue
            proj = project_for(f) if project_for else ""
            if ext_root is not None:                       # someone else's repo: README + docs only, as reference
                if ext in DOC_EXT:
                    out.files.append((f, "reference"))
                    by_size[size].append(f)                # the same dump copied to five folders is imported once
                    out.per_project[proj]["docs"] += 1
                    out.counts["external_docs"] += 1
                else:
                    out.counts["external_code_skipped"] += 1
                continue
            by_size[size].append(f)
            if ext in DOC_EXT:
                out.files.append((f, None))
                out.per_project[proj]["docs"] += 1
                out.counts["docs"] += 1
            else:
                code[proj].append((_score(f.relative_to(root), size), f, None))

    for proj, items in code.items():                        # code budget per project, best first
        items.sort(key=lambda x: -x[0])
        for _rank, f, coll in items[:budget]:
            out.files.append((f, coll))
        out.per_project[proj]["code"] += min(len(items), budget)
        out.per_project[proj]["code_over_budget"] += max(0, len(items) - budget)
        out.counts["code"] += min(len(items), budget)
        out.counts["code_over_budget"] += max(0, len(items) - budget)

    planned = {f for f, _ in out.files}                     # duplicates: same size + same content → keep the first
    dupes: set[Path] = set()
    for size, group in by_size.items():
        group = [g for g in group if g in planned]
        if len(group) < 2 or size == 0:
            continue
        for f in group:
            if fps is None:
                fp = _fingerprint(f, size)
            else:                                           # reuse last plan's fingerprint while the size is unchanged
                old = fps.get(str(f))
                fp = old[1] if old and old[0] == size else _fingerprint(f, size)
                fps[str(f)] = [size, fp]
            key = (size, fp)
            if key in seen_hash:
                dupes.add(f)
                out.duplicates[str(f)] = str(seen_hash[key])
            else:
                seen_hash[key] = f
    if dupes:
        out.files = [(f, c) for f, c in out.files if f not in dupes]
        out.counts["duplicates"] = len(dupes)
    out.keep = {os.path.normcase(os.path.abspath(f)) for f, _ in out.files}
    return out
