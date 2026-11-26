"""`kbos owed --all` (M73 part 2): the owner's one view across companies. Owner-only and read-only.

Each company is its own workspace with its own database. This opens each one read-only, asks for its open actions
(title, who, which way, due) and lists them side by side under the workspace's name. It never copies anything from
one database into another, into recall or into an AI tool's context. It isn't an MCP tool, and the guard blocks it
from a session working inside a company's folder.

Where to look: `[world] workspaces` in settings.toml, or else the `[guard] isolate` folders (the same "folder whose
children are companies"). A folder that is itself a workspace counts too.
"""

from __future__ import annotations

import os
import sqlite3
import tomllib
from pathlib import Path
from urllib.parse import quote

from . import vocab as V

DB_SPOTS = ("data/kbos/kbos.sqlite", "data/kbos.sqlite", "kbos.sqlite")   # a KBOS Starter client, an install, a bare data dir


def roots(settings_path: Path | None = None) -> list[Path]:
    from ..paths import settings_file
    path = settings_path or (Path(os.environ["KBOS_SETTINGS"]) if os.environ.get("KBOS_SETTINGS") else settings_file())
    data = tomllib.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    found = data.get("world", {}).get("workspaces") or data.get("guard", {}).get("isolate") or []
    return [Path(p) for p in found]


def _db(folder: Path) -> Path | None:
    return next((folder / s for s in DB_SPOTS if (folder / s).is_file()), None)


def workspaces(folders: list[Path]) -> list[tuple[str, Path]]:
    """(name, database) for each workspace under the given folders, in name order."""
    out = []
    for f in folders:
        if _db(f):
            out.append((f.name, _db(f)))
            continue
        if f.is_dir():
            out += [(c.name, _db(c)) for c in sorted(f.iterdir()) if c.is_dir() and not c.name.startswith((".", "_")) and _db(c)]
    return out


def owed_all(folders: list[Path]) -> list[dict]:
    """[{workspace, actions | error}]: each workspace's open actions, read from its own database only."""
    out = []
    for name, db in workspaces(folders):
        try:
            conn = sqlite3.connect(f"file:{quote(db.as_posix(), safe='/:')}?mode=ro", uri=True)
            conn.row_factory = sqlite3.Row
            try:
                rows = conn.execute(
                    "SELECT a.title, a.direction, a.due_on, p.name AS person FROM world_actions a "
                    "LEFT JOIN world_people p ON p.id=a.person_id WHERE a.status=? "
                    "ORDER BY a.due_on IS NULL, a.due_on", (V.OPEN,)).fetchall()
            finally:
                conn.close()
            out.append({"workspace": name, "actions": [dict(r) for r in rows]})
        except sqlite3.DatabaseError as exc:
            why = "not updated yet (run kbos up there)" if "no such table" in str(exc) else "can't be read (encrypted?)"
            out.append({"workspace": name, "error": why})
    return out
