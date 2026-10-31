"""SQLite connection + migrations. The only module that opens the database.

WAL mode + busy_timeout let the API and the worker share one file safely (short transactions only).
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from importlib import resources
from pathlib import Path
from typing import Any, Iterator


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def connect(path: Path | str) -> sqlite3.Connection:
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=30, isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 30000")
    if str(path) != ":memory:":
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA synchronous = NORMAL")
        conn.execute("PRAGMA journal_size_limit = 67108864")   # shrink the WAL back to 64 MB after a checkpoint
    return conn


def migrate(conn: sqlite3.Connection) -> list[str]:
    """Apply any migrations/*.sql not yet recorded. Returns names applied.

    Read-only when the database is current: no write statement runs, so opening KBOS (`kbos mcp`, any CLI command)
    never waits on the write lock while a sync or import is writing."""
    files = sorted(
        (f for f in resources.files("kbos.storage.migrations").iterdir() if f.name.endswith(".sql")),
        key=lambda f: f.name,
    )
    has_table = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_migrations'").fetchone()
    done = {r["name"] for r in conn.execute("SELECT name FROM schema_migrations")} if has_table else set()
    if has_table and all(f.name in done for f in files):
        return []
    conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations (name TEXT PRIMARY KEY, applied_at TEXT NOT NULL)")
    applied = []
    for f in files:
        if f.name in done:
            continue
        sql = f.read_text(encoding="utf-8")
        conn.executescript("BEGIN;\n" + sql + f"\nINSERT INTO schema_migrations VALUES ('{f.name}', '{now()}');\nCOMMIT;")
        applied.append(f.name)
    return applied


@contextmanager
def tx(conn: sqlite3.Connection, immediate: bool = False) -> Iterator[sqlite3.Connection]:
    """Short write transaction. Use immediate=True when claiming leases. Inside an already-open transaction (a batched
    import) it becomes a SAVEPOINT, so one failing file rolls back only itself."""
    if conn.in_transaction:
        name = f"sp_{id(conn)}_{os.urandom(3).hex()}"
        conn.execute(f"SAVEPOINT {name}")
        try:
            yield conn
            conn.execute(f"RELEASE {name}")
        except BaseException:
            conn.execute(f"ROLLBACK TO {name}")
            conn.execute(f"RELEASE {name}")
            raise
        return
    conn.execute("BEGIN IMMEDIATE" if immediate else "BEGIN")
    try:
        yield conn
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise


SYSTEM_RUN = "_system"  # events not tied to a research run (memory writes, imports) — feeds the live brain view


def activity(conn: sqlite3.Connection, type: str, message: str, data: dict | None = None) -> None:
    """Record a system-wide activity event. Never inside a caller's transaction-critical path: failures are ignored.
    Inside an HTTP request the event carries its request id, so a chat's judge, model and tool calls share one trace."""
    from ..observability import current_request_id
    if rid := current_request_id():
        data = {"request_id": rid, **(data or {})}
    args = (SYSTEM_RUN, None, type, None, message[:500], json.dumps(data or {}, default=str), now())
    try:
        from ..brains.scope import event_scope         # which brain this happened in (M40)
        conn.execute("INSERT INTO events (run_id, task_id, type, stage, message, data, created_at, scope) VALUES (?,?,?,?,?,?,?,?)",
                     (*args, event_scope(conn, SYSTEM_RUN, data)))
    except sqlite3.OperationalError:                  # before migration 0025
        try:
            conn.execute("INSERT INTO events (run_id, task_id, type, stage, message, data, created_at) VALUES (?,?,?,?,?,?,?)", args)
        except sqlite3.Error:
            pass
    except sqlite3.Error:
        pass


def row(r: sqlite3.Row | None, json_fields: tuple[str, ...] = ()) -> dict[str, Any] | None:
    if r is None:
        return None
    d = dict(r)
    for k in json_fields:
        if k in d and isinstance(d[k], str):
            try:
                d[k] = json.loads(d[k])
            except json.JSONDecodeError:
                pass
    return d


def rows(rs: list[sqlite3.Row], json_fields: tuple[str, ...] = ()) -> list[dict[str, Any]]:
    return [row(r, json_fields) for r in rs]  # type: ignore[misc]


class Database:
    """Migrates once, then hands out one connection per thread (transactions never interleave)."""

    def __init__(self, path: Path | str):
        self.path = path
        self._local = threading.local()
        self._shared = connect(path) if str(path) == ":memory:" else None
        migrate(self.conn)

    @property
    def conn(self) -> sqlite3.Connection:
        if self._shared is not None:  # in-memory DBs can't be shared across connections
            return self._shared
        c = getattr(self._local, "conn", None)
        if c is None:
            c = self._local.conn = connect(self.path)
        return c

    def close(self) -> None:
        c = getattr(self._local, "conn", None) or self._shared
        if c is not None:
            c.close()
