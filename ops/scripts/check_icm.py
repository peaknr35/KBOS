"""ICM structure check: the repo keeps explaining itself.

Rules (each failure names the file and the fix):
  1. Every tracked folder with 2+ entries has a CONTEXT.md. A one-file folder may skip it if its parent's
     CONTEXT.md names it.
  2. CLAUDE.md stays a router (<= 60 lines); a CONTEXT.md stays a contract (<= 150 lines).
  3. Relative markdown links in CLAUDE.md, README.md and every CONTEXT.md / docs page resolve.
  4. Every backticked repo path in the root routing files (CLAUDE.md, CONTEXT.md, AGENTS.md) exists.
  5. Local only (gitignored, so skipped in a fresh clone): the private folders that exist (data/, references-private/,
     _archive/) each explain themselves with a CONTEXT.md.
  6. Local only, when the wiki vault `KB OS/` exists: it has its router (AGENTS.md + CLAUDE.md), a CONTEXT.md in every
     type folder that holds pages, and an index.md / log.md small enough to read (fix: `kbos wiki layout`).

  7. Every folder guide (CONTEXT.md below the root) carries a work contract: Load, Skip, Process, Outputs, Human check
     (or a stage contract with Inputs / Process / Outputs headings).

Usage: python ops/scripts/check_icm.py [ROOT]     exit 0 = clean, 1 = problems (printed)
"""

from __future__ import annotations

import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path, PurePosixPath

MAX_ROUTER_LINES = 60
MAX_CONTRACT_LINES = 150
SKIP_DIRS = ("node_modules", "dist", "__pycache__")
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
TICK = re.compile(r"`([^`\s]+)`")


# Private or generated folders a walk without git must skip (the same ones .gitignore keeps out).
PRIVATE = {"data", "KB OS", "references-private", "_archive", ".venv", ".git", "dist", "build", ".pytest_cache",
           ".ruff_cache", ".idea", ".vscode", "kbos.egg-info"}


def tracked_files(root: Path) -> list[str]:
    """The repo's files: from git when it's there, otherwise a walk that skips private and generated folders (a
    download without git, a sandbox)."""
    try:
        out = subprocess.run(["git", "-c", "safe.directory=*", "ls-files", "--cached", "--others", "--exclude-standard"],
                             cwd=root, capture_output=True, text=True, check=True).stdout
        files = out.splitlines()
    except (FileNotFoundError, subprocess.CalledProcessError):
        ignore = root / ".gitignore"
        skip = PRIVATE | ({ln.strip().strip("/") for ln in ignore.read_text(encoding="utf-8").splitlines()
                           if ln.strip() and not ln.startswith(("#", "!")) and not any(c in ln for c in "*?[")}
                          if ignore.is_file() else set())
        files = []
        for p in root.rglob("*"):
            rel = p.relative_to(root).parts
            if p.is_file() and not any(part in skip or part.endswith(".egg-info") for part in rel) and "/".join(rel) not in skip:
                files.append("/".join(rel))
    return [f for f in files if f and not any(s in f.split("/") for s in SKIP_DIRS) and (root / f).exists()]


def check(root: Path) -> list[str]:
    files = tracked_files(root)
    problems: list[str] = []
    children: dict[str, set[str]] = defaultdict(set)
    for f in files:
        p = PurePosixPath(f)
        parts = p.parts
        for i in range(len(parts)):
            parent = "/".join(parts[:i]) or "."
            children[parent].add(parts[i])
    dirs = [d for d in children if d != "."]

    # 1. contracts
    for d in sorted(dirs):
        entries = children[d]
        if "CONTEXT.md" in entries:
            continue
        if len(entries) >= 2:
            problems.append(f"{d}/: {len(entries)} entries but no CONTEXT.md (copy factory/templates/folder-CONTEXT.md)")
            continue
        parent = str(PurePosixPath(d).parent)
        parent_ctx = root / parent / "CONTEXT.md" if parent != "." else root / "CONTEXT.md"
        name = PurePosixPath(d).name
        if not parent_ctx.exists() or name not in parent_ctx.read_text(encoding="utf-8"):
            problems.append(f"{d}/: one-file folder not named in {parent_ctx.relative_to(root).as_posix()}")

    # 2. sizes
    for f in files:
        name = PurePosixPath(f).name
        if f == "CLAUDE.md" or name == "CONTEXT.md":
            limit = MAX_ROUTER_LINES if f == "CLAUDE.md" else MAX_CONTRACT_LINES
            n = len((root / f).read_text(encoding="utf-8").splitlines())
            if n > limit:
                problems.append(f"{f}: {n} lines (limit {limit}); move detail to a shelf and link it")

    # 3. links
    docs = [f for f in files if f.endswith(".md") and (f in ("CLAUDE.md", "README.md", "AGENTS.md")
                                                       or PurePosixPath(f).name == "CONTEXT.md" or f.startswith("docs/"))]
    for f in docs:
        text = (root / f).read_text(encoding="utf-8")
        for target in LINK.findall(text):
            if re.match(r"^[a-z]+:", target) or target.startswith("#"):
                continue
            path = target.split("#")[0]
            if path and not ((root / f).parent / path).exists():
                problems.append(f"{f}: broken link → {target}")

    # 4. routes in the root routers
    tops = {PurePosixPath(f).parts[0] for f in files}
    for f in ("CLAUDE.md", "CONTEXT.md", "AGENTS.md"):
        if not (root / f).exists():
            continue
        for ref in TICK.findall((root / f).read_text(encoding="utf-8")):
            ref = ref.rstrip(".,:;")
            if "/" not in ref or any(c in ref for c in "<>*{}$|") or ref.startswith(("http", "-")):
                continue
            if ref.split("/")[0] in tops and not (root / ref).exists():
                problems.append(f"{f}: routes to `{ref}`, which does not exist")

    # 5. private folders explain themselves too
    for d in PRIVATE_DIRS:
        if (root / d).is_dir() and not (root / d / "CONTEXT.md").exists():
            problems.append(f"{d}/: private folder with no CONTEXT.md (say what each part holds and what agents may read)")

    # 6. the wiki vault's ICM layer
    problems += check_vault(root / VAULT)
    return problems


PRIVATE_DIRS = ("data", "references-private", "_archive")
VAULT = "KB OS"
VAULT_FOLDERS = ("sources", "projects", "entities", "concepts", "answers", "overviews", "loops", "daily", "notebooklm")
MAX_VAULT_INDEX = 20 * 1024        # index.md is a hub; the catalog lives in <folder>/_index/ shards
MAX_VAULT_LOG = 128 * 1024         # log.md holds the latest entries; history lives in log/YYYY-MM.md


def check_vault(vault: Path) -> list[str]:
    if not vault.is_dir():
        return []
    fix = "run `kbos wiki layout`"
    out = [f"{VAULT}/{n}: missing ({fix})" for n in ("AGENTS.md", "CLAUDE.md") if not (vault / n).exists()]
    for folder in VAULT_FOLDERS:
        d = vault / folder
        if d.is_dir() and any(d.glob("*.md")) and not (d / "CONTEXT.md").exists():
            out.append(f"{VAULT}/{folder}/: pages but no CONTEXT.md ({fix})")
    for name, limit in (("index.md", MAX_VAULT_INDEX), ("log.md", MAX_VAULT_LOG)):
        f = vault / name
        if f.exists() and f.stat().st_size > limit:
            out.append(f"{VAULT}/{name}: {f.stat().st_size // 1024} KB (limit {limit // 1024} KB): agents can't read it ({fix})")
    return out


CONTRACT_PARTS = ("**Load:**", "**Skip:**", "**Process:**", "**Outputs:**", "**Human check:**")


def has_contract(text: str) -> bool:
    """A folder guide says how to work there: the "Work here" block (Load, Skip, Process, Outputs, Human check), or a
    stage contract with Inputs / Process / Outputs headings."""
    if all(k in text for k in CONTRACT_PARTS):
        return True
    heads = {h.strip().lower() for h in re.findall(r"(?m)^##+ (.+)$", text)}
    return {"inputs", "process", "outputs"} <= heads


def contract_report(root: Path) -> tuple[list[str], list[str], int]:
    """(folders whose CONTEXT.md has a work contract, folders whose guide lacks one, folders explained by their parent).
    Every folder is one or the other: its own guide with a contract, or a one-file folder its parent's guide names
    (rule 1 checks that). The root CONTEXT.md is a router, not a work folder."""
    files = tracked_files(root)
    folders = {str(PurePosixPath(f).parent) for f in files} - {"."}
    for f in list(folders):                      # every ancestor is a folder too
        parts = PurePosixPath(f).parts
        folders |= {"/".join(parts[:i]) for i in range(1, len(parts))}
    done, todo = [], []
    for d in sorted(folders):
        ctx = root / d / "CONTEXT.md"
        if ctx.is_file():
            (done if has_contract(ctx.read_text(encoding="utf-8", errors="ignore")) else todo).append(d)
    return done, todo, len(folders) - len(done) - len(todo)


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    root = Path(args[0]) if args else Path(__file__).resolve().parents[2]
    problems = check(root)
    for p in problems:
        print("✗", p)
    try:                                   # M53: parts of the code with no written reason are a warning, not a failure
        sys.path.insert(0, str(root / "app" / "src"))
        from kbos.cli.architecture import unexplained
        for part in unexplained():
            print(f"! app/src/kbos/{part}/ has no recorded reason (an ADR, a milestone spec, or a `Why:` line in its CONTEXT.md)")
    except Exception:  # noqa: BLE001 - the check runs without KBOS installed too
        pass
    done, todo, by_parent = contract_report(root)
    for d in todo:                         # rule 7: a folder guide without a work contract is a problem
        problems.append(f"{d}/CONTEXT.md: no work contract (Load, Skip, Process, Outputs, Human check; copy factory/templates/folder-CONTEXT.md)")
        print("✗", problems[-1])
    print(f"folders explained: {len(done) + by_parent} of {len(done) + len(todo) + by_parent} "
          f"({len(done)} by their own guide with a work contract, {by_parent} one-file folders by their parent's guide)")
    print("ICM check:", "clean" if not problems else f"{len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
