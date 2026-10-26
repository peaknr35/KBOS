"""ICM structure check: the repo keeps explaining itself.

Rules (each failure names the file and the fix):
  1. Every tracked folder with 2+ entries has a CONTEXT.md. A one-file folder may skip it if its parent's
     CONTEXT.md names it.
  2. CLAUDE.md stays a router (<= 60 lines); a CONTEXT.md stays a contract (<= 150 lines).
  3. Relative markdown links in CLAUDE.md, README.md and every CONTEXT.md / docs page resolve.
  4. Every backticked repo path in the root routing files (CLAUDE.md, CONTEXT.md, AGENTS.md) exists.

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


def tracked_files(root: Path) -> list[str]:
    out = subprocess.run(["git", "-c", "safe.directory=*", "ls-files", "--cached", "--others", "--exclude-standard"],
                         cwd=root, capture_output=True, text=True, check=True).stdout
    return [f for f in out.splitlines() if f and not any(s in f.split("/") for s in SKIP_DIRS) and (root / f).exists()]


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
    return problems


def main() -> int:
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
    problems = check(root)
    for p in problems:
        print("✗", p)
    print("ICM check:", "clean" if not problems else f"{len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
