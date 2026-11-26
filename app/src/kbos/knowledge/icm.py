"""ICM on ingest (M75): every imported folder gets an ICM map; files move only on the owner's yes, folder by folder.

The Interpretable Context Methodology sorts a workspace by what each file is FOR. Every ingested file gets one role:

  catalog   routes: README, CLAUDE.md, AGENTS.md, index, the root CONTEXT.md
  contract  how a step works: a folder's CONTEXT.md, a spec, workflow, SOP, playbook, checklist, brief
  factory   stable reference: config, templates, schemas, style, brand, policies, glossaries, references/
  product   the work itself: notes, drafts, outputs, code, data
  dead      archive / backup / old folders, copies, .bak, "(1)" files, exact duplicates

`build` makes the map from the import plan (no model call), `save` writes it under `<data>/icm/<project>/` (map.json,
router.md, folders/<path>/CONTEXT.md), `annotate` puts each document's role and folder in its metadata, `plan_moves`
proposes a conservative move plan, and `apply` / `undo` carry out one approved folder group and reverse it. Nothing
here writes into the owner's folders except `apply`, and `apply` runs only from the owner's command.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path

ROLES = ("catalog", "contract", "factory", "product", "dead")
CATALOG, CONTRACT, FACTORY, PRODUCT, DEAD = ROLES

CATALOG_NAMES = re.compile(r"^(readme(\..+)?|claude\.md|agents\.md|index\.md|_index\.md|map\.md|toc\.md)$", re.I)
CONTRACT_WORDS = re.compile(r"(^|[\s_.-])(context|spec|specs|contract|workflow|playbook|sop|process|checklist|brief|"
                            r"requirements|runbook|procedure)([\s_.-]|$)", re.I)
FACTORY_DIRS = {"config", "configs", "settings", "templates", "template", "_templates", "_system", "references",
                "reference", "refs", "schema", "schemas", "styles", "style", "brand", "branding", "guidelines",
                "policies", "factory", "assets"}
FACTORY_WORDS = re.compile(r"(^|[\s_.-])(template|guideline|guidelines|style|styleguide|brand|schema|policy|policies|"
                           r"rules|glossary|tone|voice)([\s_.-]|$)", re.I)
CONFIG_EXT = {".toml", ".yaml", ".yml", ".ini", ".cfg", ".conf", ".env.example"}
DEAD_DIRS = {"_archive", "archive", "archived", "old", "backup", "backups", "deprecated", "trash", "_old", "obsolete"}
DEAD_NAME = re.compile(r"(^copy of |[\s_-]copy(\s*\(\d+\))?$|\(\d+\)$|^~\$|[\s_.-](old|bak|backup|orig|unused)$)", re.I)
DEAD_EXT = {".bak", ".old", ".orig", ".tmp"}
CODE_EXT = {".py", ".js", ".ts", ".tsx", ".jsx", ".go", ".rs", ".java", ".cs", ".rb", ".php", ".c", ".cpp", ".h",
            ".swift", ".kt", ".sql", ".sh", ".ps1"}


def slug(root: Path) -> str:
    """A folder name for this root's map: its name plus a short hash of its full path (two roots never collide)."""
    clean = re.sub(r"[^A-Za-z0-9_.-]+", "-", root.name or "root").strip("-") or "root"
    return f"{clean[:48]}-{hashlib.sha1(str(root).lower().encode()).hexdigest()[:8]}"


def classify(path: Path, root: Path, duplicate: bool = False) -> tuple[str, str]:
    """(role, why) for one file."""
    rel = path.relative_to(root)
    parts = [p.lower() for p in rel.parts[:-1]]
    name, stem, ext = path.name, path.stem, path.suffix.lower()
    if duplicate:
        return DEAD, "an exact copy of another file"
    if set(parts) & DEAD_DIRS:
        return DEAD, "sits in an archive or backup folder"
    if ext in DEAD_EXT or DEAD_NAME.search(stem) or name.startswith("~$"):
        return DEAD, "named like a copy or backup"
    if CATALOG_NAMES.match(name) or (name.lower() == "context.md" and not parts):
        return CATALOG, "routes: says where things are"
    if name.lower() == "context.md" or CONTRACT_WORDS.search(stem):
        return CONTRACT, "says how a step or folder works"
    if set(parts) & FACTORY_DIRS or FACTORY_WORDS.search(stem) or ext in CONFIG_EXT or name.lower().endswith(".env.example"):
        return FACTORY, "stable reference reused across work"
    return PRODUCT, "the work itself"


def _first_line(text: str, after: str | None = None) -> str:
    lines = text.splitlines()
    if after:
        for i, ln in enumerate(lines):
            if ln.strip().lower().startswith(after):
                lines = lines[i + 1:]
                break
        else:
            return ""
    title = ""
    for ln in lines:
        raw = ln.strip()
        if raw.startswith("#"):                              # a heading: kept only if no sentence follows it
            title = title or raw.lstrip("#").strip()
            continue
        if raw and not raw.startswith(("|", "---", "<!--", "```")):
            return raw[:200]
    return title[:200]


def _purpose(folder: Path, files: list[dict]) -> tuple[str, str]:
    """(purpose, where it came from): the folder's own CONTEXT.md, else its README, else counted from its files."""
    for name, after in (("CONTEXT.md", "## purpose"), ("CONTEXT.md", None), ("README.md", None)):
        f = folder / name
        if f.is_file():
            try:
                line = _first_line(f.read_text(encoding="utf-8", errors="replace")[:4000], after)
            except OSError:
                line = ""
            if line:
                return line, name
    roles = Counter(x["role"] for x in files)
    code = sum(1 for x in files if Path(x["path"]).suffix.lower() in CODE_EXT)
    kind = "code" if code > len(files) / 2 else "documents"
    top = ", ".join(f"{n} {r}" for r, n in roles.most_common(3))
    return f"{len(files)} {kind} ({top})", "inferred"


def _git_root(path: Path, root: Path, cache: dict) -> str | None:
    """The git repository a file sits in, inside the ingested root, or None."""
    d = path.parent
    chain = []
    while True:
        key = str(d)
        if key in cache:
            found = cache[key]
            break
        chain.append(key)
        if (d / ".git").exists():
            found = key
            break
        if d == root or d.parent == d:
            found = None
            break
        d = d.parent
    for k in chain:
        cache[k] = found
    return found


def build(root: Path, plan, project: str = "") -> dict:
    """The ICM map of one ingested folder, from its import plan."""
    root = root.resolve()
    dupes = {os.path.normcase(os.path.abspath(k)): v for k, v in (getattr(plan, "duplicates", {}) or {}).items()}
    paths = [(Path(f).resolve(), False) for f, _ in plan.files] + [(Path(k), True) for k in dupes]
    git_cache: dict = {}
    files, folders = [], {}
    for p, dup in paths:
        try:
            rel = p.relative_to(root)
        except ValueError:
            continue
        role, why = classify(p, root, dup)
        entry = {"path": rel.as_posix(), "role": role, "why": why, "git": bool(_git_root(p, root, git_cache))}
        if dup:
            original = Path(dupes[os.path.normcase(os.path.abspath(p))]).resolve()
            entry["copy_of"] = original.relative_to(root).as_posix() if original.is_relative_to(root) else str(original)
        files.append(entry)
        folders.setdefault(rel.parent.as_posix() if rel.parent.as_posix() != "." else "", []).append(entry)
    out_folders = []
    for rel, items in sorted(folders.items()):
        purpose, source = _purpose(root / rel if rel else root, items)
        out_folders.append({"path": rel, "purpose": purpose, "purpose_from": source,
                            "has_contract": (root / rel / "CONTEXT.md").is_file() if rel else (root / "CONTEXT.md").is_file(),
                            "files": len(items), "roles": dict(Counter(x["role"] for x in items))})
    roles = Counter(x["role"] for x in files)
    with_contract = sum(1 for f in out_folders if f["has_contract"])
    return {"root": str(root), "project": project or root.name, "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "already_icm": (root / "CLAUDE.md").is_file() or (root / "CONTEXT.md").is_file(),
            "roles": {r: roles.get(r, 0) for r in ROLES}, "folders": out_folders, "files": files,
            "walk": {"router": (root / "CLAUDE.md").is_file() or (root / "CONTEXT.md").is_file() or (root / "README.md").is_file(),
                     "folders_with_contract": f"{with_contract}/{len(out_folders)}", "dead": roles.get(DEAD, 0)}}


def render_router(m: dict) -> str:
    """The catalog for the whole folder: where everything lives, by ICM role. Routes; holds no content."""
    lines = [f"# {m['project']} — ICM router", "", f"Built by KBOS on ingest from `{m['root']}` ({m['built_at'][:10]}). "
             "A map, not a copy: your files stay where they are.", "",
             "| Role | Files |", "|---|---|"] + [f"| {r} | {m['roles'][r]} |" for r in ROLES] + \
            ["", "## Where things live", "| Folder | Purpose | Contract | Files |", "|---|---|---|---|"]
    for f in m["folders"][:60]:
        lines.append(f"| `{f['path'] or '.'}` | {f['purpose']} | {'yes' if f['has_contract'] else 'draft in KBOS'} | {f['files']} |")
    if len(m["folders"]) > 60:
        lines.append(f"| … | {len(m['folders']) - 60} more folders: `kbos icm show {m['project']} <folder>` | | |")
    lines += ["", "## Walk test", f"- Entry file present: {'yes' if m['walk']['router'] else 'no (add a README or CONTEXT.md at the top)'}",
              f"- Folders with their own contract: {m['walk']['folders_with_contract']}",
              f"- Dead files (archive candidates): {m['walk']['dead']} — see `kbos icm moves {m['project']}`"]
    return "\n".join(lines) + "\n"


def render_folder(m: dict, folder: dict) -> str:
    """A draft CONTEXT.md for one folder: its purpose and its files by role. The owner may copy it into the folder."""
    items = [x for x in m["files"] if (Path(x["path"]).parent.as_posix() if Path(x["path"]).parent.as_posix() != "." else "") == folder["path"]]
    lines = [f"# {folder['path'] or m['project']} — {folder['purpose']}", "",
             "## Purpose", folder["purpose"] + ("" if folder["purpose_from"] != "inferred" else " (inferred by KBOS; edit me)"), "",
             "## File map", "| File | Role | Why |", "|---|---|---|"]
    order = {r: i for i, r in enumerate(ROLES)}
    for x in sorted(items, key=lambda x: (order[x["role"]], x["path"]))[:80]:
        lines.append(f"| `{Path(x['path']).name}` | {x['role']} | {x['why']} |")
    lines += ["", "## Work here (the contract)", "- **Load:** this file, then only the file the task names.",
              "- **Skip:** files marked dead; other folders.", "- **Human check:** the owner confirms the purpose above."]
    return "\n".join(lines) + "\n"


def save(m: dict, base: Path) -> Path:
    """Write map.json, router.md and folders/<path>/CONTEXT.md under base/<slug>. Returns that folder."""
    out = base / slug(Path(m["root"]))
    (out / "folders").mkdir(parents=True, exist_ok=True)
    (out / "map.json").write_text(json.dumps(m, indent=1, ensure_ascii=False), encoding="utf-8")
    (out / "router.md").write_text(render_router(m), encoding="utf-8")
    for f in m["folders"]:
        target = out / "folders" / (f["path"] or "_root") / "CONTEXT.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(render_folder(m, f), encoding="utf-8")
    return out


def annotate(conn, m: dict) -> int:
    """Put each imported document's ICM role and folder in its metadata. Returns how many documents were labelled."""
    root, n = Path(m["root"]), 0
    by_path = {os.path.normcase(str(root / x["path"])): x for x in m["files"]}
    # one read of this folder's documents, then updates by primary key: no per-file scan of the whole table
    for doc_id, loc in conn.execute("SELECT id, location FROM documents WHERE location LIKE ? ESCAPE '\\'",
                                    (str(root).replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%",)).fetchall():
        x = by_path.get(os.path.normcase(loc or ""))
        if x:
            conn.execute("UPDATE documents SET metadata=json_set(COALESCE(NULLIF(metadata,''),'{}'), '$.icm_role', ?, "
                         "'$.icm_folder', ?) WHERE id=?", (x["role"], Path(x["path"]).parent.as_posix(), doc_id))
            n += 1
    return n


def load(base: Path, name: str) -> dict | None:
    """The saved map whose project name, folder name or slug is `name` (newest first)."""
    if not base.is_dir():
        return None
    found = []
    for d in base.iterdir():
        f = d / "map.json"
        if f.is_file():
            try:
                m = json.loads(f.read_text(encoding="utf-8"))
            except ValueError:
                continue
            if name.lower() in (m.get("project", "").lower(), Path(m.get("root", "")).name.lower(), d.name.lower()):
                found.append(m)
    return max(found, key=lambda m: m.get("built_at", "")) if found else None


def maps(base: Path) -> list[dict]:
    out = []
    for d in sorted(base.iterdir()) if base.is_dir() else []:
        try:
            m = json.loads((d / "map.json").read_text(encoding="utf-8"))
            out.append({"project": m["project"], "root": m["root"], "built_at": m["built_at"], "roles": m["roles"]})
        except (OSError, ValueError, KeyError):
            continue
    return out


# ---------------- the move plan (proposed; applied only by the owner, one folder group at a time) ----------------
def plan_moves(m: dict) -> list[dict]:
    """Conservative moves: dead files → _archive/<date>/, duplicates → _archive/duplicates/, loose top-level factory
    files → references/. Never a file inside a git repository, never onto an existing file."""
    root, today, moves = Path(m["root"]), date.today().isoformat(), []
    for x in m["files"]:
        rel = Path(x["path"])
        if x["git"] or (rel.parts and rel.parts[0].lower() in DEAD_DIRS):
            continue
        if x["role"] == DEAD:
            to = Path("_archive") / ("duplicates" if "copy_of" in x else today) / rel
        elif x["role"] == FACTORY and len(rel.parts) == 1:
            to = Path("references") / rel
        else:
            continue
        if (root / to).exists():
            continue
        moves.append({"from": rel.as_posix(), "to": to.as_posix(), "group": rel.parent.as_posix() if len(rel.parts) > 1 else ".",
                      "role": x["role"], "why": x["why"]})
    return moves


def apply(m: dict, moves: list[dict], group: str | None, undo_dir: Path) -> dict:
    """Move the approved group (`group` = a source folder, or None for all). Writes an undo list first-to-last."""
    root = Path(m["root"])
    chosen = [mv for mv in moves if group is None or mv["group"] == group]
    done, skipped = [], []
    for mv in chosen:
        src, dst = root / mv["from"], root / mv["to"]
        if not src.is_file() or dst.exists():
            skipped.append({**mv, "reason": "gone" if not src.is_file() else "destination exists"})
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        os.replace(src, dst)
        done.append({"from": mv["from"], "to": mv["to"]})
    undo = None
    if done:
        undo_dir.mkdir(parents=True, exist_ok=True)
        undo = undo_dir / f"undo-{datetime.now().strftime('%Y%m%dT%H%M%S')}.json"
        undo.write_text(json.dumps({"root": str(root), "moves": done}, indent=1), encoding="utf-8")
    return {"moved": done, "skipped": skipped, "undo": str(undo) if undo else None}


def undo(undo_dir: Path) -> dict:
    """Reverse the newest apply: every file goes back if its old place is free. The undo list is then retired."""
    lists = sorted(undo_dir.glob("undo-*.json")) if undo_dir.is_dir() else []
    if not lists:
        return {"restored": [], "skipped": [], "note": "nothing to undo"}
    f = lists[-1]
    data = json.loads(f.read_text(encoding="utf-8"))
    root, restored, skipped = Path(data["root"]), [], []
    for mv in reversed(data["moves"]):
        src, dst = root / mv["to"], root / mv["from"]
        if src.is_file() and not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            os.replace(src, dst)
            restored.append(mv)
        else:
            skipped.append(mv)
    f.rename(f.with_suffix(".done"))
    return {"restored": restored, "skipped": skipped, "root": str(root)}
