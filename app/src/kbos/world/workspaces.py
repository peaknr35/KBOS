"""Workspaces (M73 part 7): a project folder registered with KBOS, with its own git and a secret scan before every
commit. `kbos workspace add <name> <folder>` registers it; `kbos work-on <name>` shows where it is and what's open there.

The registry is one JSON file in the data folder (`Settings.workspaces_file`). Registering never moves or deletes
anything: it may run `git init` in the folder (only if it has no repository) and adds a pre-commit hook only if the
folder has none of its own, so an existing hook is never replaced. When the repository sets `core.hooksPath`, the
hook goes there (git never runs `.git/hooks` then), but only if that folder is inside the workspace; a shared hooks
folder elsewhere is left alone and the result says the scan is not active.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from ..storage.atomic import atomic_write_text

NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")
HOOK_MARK = "kbos-secret-scan"


def load(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    except ValueError:
        data = {}
    return data if isinstance(data, dict) else {}


def _save(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def hook_script(python: str | None = None) -> str:
    """The pre-commit hook: scan what's staged with KBOS's own key patterns, stop the commit on a hit (file:line only)."""
    py = (python or sys.executable).replace("\\", "/")
    return (f"#!/bin/sh\n# {HOOK_MARK}: added by kbos workspace add; delete this file to stop it\n"
            f'"{py}" -m kbos.world.workspaces --scan-staged || exit 1\n')


def scan_staged(cwd: Path | None = None) -> list[str]:
    """file:line for every staged line that looks like a key or password. Never prints the value."""
    from ..logging_setup import looks_like_key
    diff = subprocess.run(["git", "diff", "--cached", "--unified=0", "--no-color"], cwd=cwd, capture_output=True,
                          text=True, encoding="utf-8", errors="replace").stdout
    hits, file, line = [], "", 0
    for row in diff.splitlines():
        if row.startswith("+++ "):
            file = row[6:] if row.startswith("+++ b/") else row[4:]
        elif row.startswith("@@"):
            m = re.search(r"\+(\d+)", row)
            line = int(m.group(1)) - 1 if m else 0
        elif row.startswith("+") and not row.startswith("+++"):
            line += 1
            if looks_like_key(row[1:]) and "not-a-secret" not in row:
                hits.append(f"{file}:{line}")
    return hits


def _hooks_dir(folder: Path) -> tuple[Path | None, str]:
    """(where git runs this repo's hooks, the core.hooksPath setting). None when that setting points outside the folder."""
    raw = subprocess.run(["git", "config", "--get", "core.hooksPath"], cwd=folder, capture_output=True, text=True,
                         encoding="utf-8", errors="replace").stdout.strip() if shutil.which("git") else ""
    if not raw:
        return folder / ".git" / "hooks", ""
    hooks = Path(raw).expanduser()
    hooks = (hooks if hooks.is_absolute() else folder / hooks).resolve()       # git reads a relative path from the repo
    return (hooks if hooks.is_relative_to(folder) else None), raw


def add(path: Path, name: str, folder: Path, git: bool = True) -> dict:
    """Register `folder` as workspace `name`. Returns what was done (registered, git_init, hook)."""
    if not NAME.match(name):
        raise ValueError("a workspace name is letters, digits, dot, dash or underscore (up to 64)")
    folder = folder.expanduser().resolve()
    if not folder.is_dir():
        raise ValueError(f"{folder} isn't a folder")
    data = load(path)
    taken = {n for n, w in data.items() if Path(w["folder"]) == folder and n != name}
    if taken:
        raise ValueError(f"{folder} is already the workspace {', '.join(taken)}")
    done = {"registered": name, "git_init": False, "hook": "kept yours"}
    if git and not (folder / ".git").exists() and shutil.which("git"):
        subprocess.run(["git", "init", "-q"], cwd=folder, check=True)
        done["git_init"] = True
    hooks, configured = _hooks_dir(folder) if (folder / ".git").is_dir() else (None, "")
    hook = hooks / "pre-commit" if hooks else None
    if not (folder / ".git").is_dir():
        done["hook"] = "none (no git)"
    elif hook is None:
        done["hook"] = f"not active: core.hooksPath is {configured}"
    else:
        if not hook.exists():
            hook.parent.mkdir(parents=True, exist_ok=True)
            hook.write_text(hook_script(), encoding="utf-8", newline="\n")
            hook.chmod(0o755)
            done["hook"] = "added"
        elif HOOK_MARK in hook.read_text(encoding="utf-8", errors="replace"):
            done["hook"] = "already there"
    data[name] = {"folder": str(folder)}
    _save(path, data)
    return done


def remove(path: Path, name: str) -> bool:
    """Forget the workspace. The folder, its git and its hook are left as they are."""
    data = load(path)
    if name not in data:
        return False
    data.pop(name)
    _save(path, data)
    return True


def get(path: Path, name: str) -> dict:
    data = load(path)
    if name not in data:
        known = ", ".join(sorted(data)) or "none yet (kbos workspace add <name> <folder>)"
        raise KeyError(f"no workspace '{name}'. Known: {known}")
    return {"name": name, **data[name]}


if __name__ == "__main__" and "--scan-staged" in sys.argv:
    found = scan_staged()
    for h in found:
        print(f"looks like a key or password: {h}  (move it to .env, or mark the line not-a-secret)", file=sys.stderr)
    sys.exit(1 if found else 0)
