"""Restore drill: prove a backup of the database can actually be brought back, and time it (`kbos backup restore-test`).

A backup nobody has restored is a hope. This takes a consistent copy of the live database (SQLite's backup API, safe
while KBOS runs; an encrypted database's copy stays encrypted), opens the copy on its own, runs SQLite's quick check,
reads every table, and compares the main tables' row counts with the live file. The copy is deleted afterwards
unless you keep it.

Written to data/backups/restore-test-last.json (doctor reads it):
    ok, checked_at, seconds (copy + verify = the data part of your recovery time), size_mb,
    tables, counts {table: [live, copy]}, newest_backup_hours (how old your newest whole copy is = data you'd lose
    if the disk died right now), broken_copies (copies in data/backups that never finished: not backups), problems [..]
"""

from __future__ import annotations

import shutil
import time
from datetime import datetime, timezone
from pathlib import Path

from .atomic import atomic_write_json
from .db import DBError, backup_file, now, open_file

KEY_TABLES = ("documents", "memories", "runs", "messages", "board_tasks", "capsules")
RESULT_NAME = "restore-test-last.json"


def result_path(data_dir: Path | str) -> Path:
    return Path(data_dir) / "backups" / RESULT_NAME


def _tables(conn) -> list[str]:
    return [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' "
                                       "ORDER BY name").fetchall()]


def _count(conn, table: str) -> int:
    return conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]


def whole(p: Path) -> bool:
    """A copy that finished: no rollback journal left beside it and a first page that isn't empty. A copy stopped
    halfway (the process ended mid-backup) keeps its -journal and an all-zero first page: it can't be opened."""
    if Path(f"{p}-journal").exists():
        return False
    try:
        with p.open("rb") as fh:
            head = fh.read(4096)
    except OSError:
        return False
    return bool(head) and any(head)


def copies(data_dir: Path | str) -> tuple[list[Path], list[Path]]:
    """(whole, broken) database copies in data/backups."""
    files = sorted(p for p in (Path(data_dir) / "backups").glob("*.sqlite") if p.is_file())
    good = [p for p in files if whole(p)]
    return good, [p for p in files if p not in good]


def newest_backup_hours(data_dir: Path | str) -> float | None:
    """Age of the newest whole database copy in data/backups (pre-migrate copies, kept restore-test copies, your own)."""
    good, _ = copies(data_dir)
    if not good:
        return None
    return round((time.time() - max(p.stat().st_mtime for p in good)) / 3600, 1)


def run(db_path: Path | str, data_dir: Path | str, keep: bool = False) -> dict:
    db, backups = Path(db_path), Path(data_dir) / "backups"
    out: dict = {"ok": False, "checked_at": now(), "problems": []}
    if not db.is_file():
        out["problems"].append(f"no database at {db}")
        return out
    backups.mkdir(parents=True, exist_ok=True)
    size = db.stat().st_size
    out["size_mb"] = round(size / 1e6, 1)
    if shutil.disk_usage(backups).free < size * 1.2:
        out["problems"].append("not enough free disk next to data/backups for a copy")
        return out
    copy = backups / f"restore-test-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}.sqlite.partial"
    start = time.perf_counter()
    try:
        live = open_file(db)
        try:
            backup_file(live, copy)
            out["copy_seconds"] = round(time.perf_counter() - start, 2)
            restored = open_file(copy)
            try:
                check = restored.execute("PRAGMA quick_check").fetchone()[0]
                if check != "ok":
                    out["problems"].append(f"SQLite quick check on the copy: {str(check)[:200]}")
                live_tables, copy_tables = _tables(live), _tables(restored)
                missing = sorted(set(live_tables) - set(copy_tables))
                if missing:
                    out["problems"].append(f"tables missing from the copy: {', '.join(missing[:10])}")
                for t in copy_tables:          # every table must read back, not just exist
                    _count(restored, t)
                out["tables"] = len(copy_tables)
                counts = {t: [_count(live, t), _count(restored, t)] for t in KEY_TABLES if t in copy_tables}
                out["counts"] = counts
                # KBOS may write between the copy and the live count; only a copy far short of the live file is wrong
                short = [t for t, (a, b) in counts.items() if b < a * 0.99 - 5]
                if short:
                    out["problems"].append(f"the copy has far fewer rows than the live database in: {', '.join(short)}")
            finally:
                restored.close()
        finally:
            live.close()
    except (*DBError, OSError, RuntimeError) as exc:     # RuntimeError: DatabaseLocked (encrypted, no key)
        out["problems"].append(f"{type(exc).__name__}: {str(exc)[:200]}")
    out["seconds"] = round(time.perf_counter() - start, 2)
    if keep and copy.exists() and not out["problems"]:
        kept = copy.with_name(copy.name.removesuffix(".partial"))
        copy.replace(kept)
        out["kept"] = str(kept)
    for p in (copy, Path(f"{copy}-wal"), Path(f"{copy}-shm"), Path(f"{copy}-journal")):
        p.unlink(missing_ok=True)
    out["newest_backup_hours"] = newest_backup_hours(data_dir)
    out["broken_copies"] = [p.name for p in copies(data_dir)[1]]    # reported, never deleted: you decide
    out["ok"] = not out["problems"]
    atomic_write_json(result_path(data_dir), out)
    return out


def last(data_dir: Path | str) -> dict | None:
    import json
    p = result_path(data_dir)
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
