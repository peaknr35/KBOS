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


# Optional encryption at rest (M62): with `pip install kbos[secure]` and KBOS_DB_KEY in .env, the whole database file
# is encrypted (SQLCipher). Everything else is unchanged; `kbos secure encrypt-db` converts an existing file.
DB_KEY_ENV = "KBOS_DB_KEY"
try:
    from sqlcipher3 import dbapi2 as _cipher
except ImportError:                    # the `secure` extra isn't installed: plain SQLite
    _cipher = None
# Catch these instead of sqlite3's own, so the same handlers work on an encrypted database.
DBError = (sqlite3.Error,) + ((_cipher.Error,) if _cipher else ())
DBOperationalError = (sqlite3.OperationalError,) + ((_cipher.OperationalError,) if _cipher else ())
PLAIN_HEADER = b"SQLite format 3\x00"


class DatabaseLocked(RuntimeError):
    """The database is encrypted and can't be opened as set up (no key, wrong key, or no SQLCipher)."""


def is_encrypted(path: Path | str) -> bool:
    """A non-empty database file whose header isn't SQLite's: encrypted."""
    p = Path(path)
    if str(path) == ":memory:" or not p.is_file() or p.stat().st_size == 0:
        return False
    with p.open("rb") as fh:
        return fh.read(16) != PLAIN_HEADER


def _quote(key: str) -> str:
    return "'" + key.replace("'", "''") + "'"


def _open_encrypted(path: Path | str, key: str):
    if _cipher is None:
        raise DatabaseLocked("the database is encrypted (or KBOS_DB_KEY is set) but SQLCipher isn't installed: "
                             "pip install kbos[secure]")
    conn = _cipher.connect(str(path), timeout=30, isolation_level=None, check_same_thread=False)
    conn.execute(f"PRAGMA key = {_quote(key)}")
    try:
        conn.execute("SELECT count(*) FROM sqlite_master").fetchone()
    except _cipher.DatabaseError as exc:
        conn.close()
        raise DatabaseLocked("KBOS_DB_KEY doesn't open this database (wrong key?)") from exc
    conn.row_factory = _cipher.Row
    return conn


def connect(path: Path | str) -> sqlite3.Connection:
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    key = os.environ.get(DB_KEY_ENV, "").strip() if str(path) != ":memory:" else ""
    if is_encrypted(path) and not key:
        raise DatabaseLocked(f"{Path(path).name} is encrypted: set {DB_KEY_ENV} in .env")
    if key and Path(path).is_file() and Path(path).stat().st_size and not is_encrypted(path):
        raise DatabaseLocked(f"{DB_KEY_ENV} is set but {Path(path).name} isn't encrypted yet: run `kbos secure encrypt-db`")
    if key:
        conn = _open_encrypted(path, key)
    else:
        conn = sqlite3.connect(str(path), timeout=30, isolation_level=None, check_same_thread=False)
        conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 30000")
    if str(path) != ":memory:":
        _use_wal(conn)
        conn.execute("PRAGMA synchronous = NORMAL")
        conn.execute("PRAGMA journal_size_limit = 67108864")   # shrink the WAL back to 64 MB after a checkpoint
    return conn


WAL_WAIT_S = 30.0   # the same wait as busy_timeout


def _use_wal(conn) -> None:
    """Switch the file to WAL. A brand-new file needs it alone for a moment, and SQLite answers "database is locked"
    at once (busy_timeout doesn't cover a journal-mode change) when another process opens the same new file then,
    e.g. the server and `kbos mcp` on a first start. So retry for as long as busy_timeout would have waited.
    A file already in WAL (every existing install) never retries: the mode is kept in the file."""
    import time
    deadline, delay = time.monotonic() + WAL_WAIT_S, 0.01
    while True:
        try:
            conn.execute("PRAGMA journal_mode = WAL")
            return
        except DBOperationalError as exc:
            if "locked" not in str(exc) and "busy" not in str(exc) or time.monotonic() >= deadline:
                raise
            time.sleep(delay)
            delay = min(delay * 2, 0.25)


def open_file(path: Path | str, readonly: bool = True):
    """A direct connection to a KBOS database file (doctor, update, the search warm-up) that works whether or not the
    file is encrypted. Read-only by default."""
    key = os.environ.get(DB_KEY_ENV, "").strip()
    if is_encrypted(path):
        if not key:
            raise DatabaseLocked(f"{Path(path).name} is encrypted: set {DB_KEY_ENV} in .env")
        conn = _open_encrypted(path, key)
        if readonly:
            conn.execute("PRAGMA query_only = 1")
        return conn
    if readonly:
        # percent-encoded (M74): a "#" or "%" in the path would otherwise end or garble the URI and open another file
        from urllib.parse import quote
        return sqlite3.connect(f"file:{quote(Path(path).as_posix(), safe='/:')}?mode=ro", uri=True, timeout=60)
    return sqlite3.connect(str(path), timeout=60)


def backup_file(conn, dest: Path | str) -> None:
    """A consistent copy of an open database (SQLite's backup API). An encrypted database's copy stays encrypted with
    the same key: a backup never leaves a plain copy behind."""
    if _cipher is not None and isinstance(conn, _cipher.Connection):
        dst = _cipher.connect(str(dest))
        dst.execute(f"PRAGMA key = {_quote(os.environ.get(DB_KEY_ENV, '').strip())}")
    else:
        dst = sqlite3.connect(str(dest))
    try:
        conn.backup(dst)
    finally:
        dst.close()


class MigrationFailed(RuntimeError):
    """A migration failed and was rolled back. The database is as it was before it; the failure is recorded in
    migration_failures (kbos doctor shows it)."""


def _statements(sql: str) -> Iterator[str]:
    """Split a migration into statements: a `;` ends one only where SQLite agrees (not inside a string, a comment or a
    trigger body)."""
    buf = ""
    for part in sql.split(";"):
        buf += part + ";"
        if sqlite3.complete_statement(buf):
            body = "\n".join(ln for ln in buf.splitlines() if not ln.strip().startswith("--")).strip()
            if body not in ("", ";"):
                yield buf.strip()
            buf = ""


def _migration_files() -> list:
    return sorted((f for f in resources.files("kbos.storage.migrations").iterdir() if f.name.endswith(".sql")),
                  key=lambda f: f.name)


def pending_migrations(conn) -> list[str]:
    """Names of shipped migrations this database hasn't applied yet (read-only)."""
    has_table = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_migrations'").fetchone()
    done = {r[0] for r in conn.execute("SELECT name FROM schema_migrations")} if has_table else set()
    return [f.name for f in _migration_files() if f.name not in done]


def _record_failure(conn, name: str, error: str) -> None:
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS migration_failures (name TEXT PRIMARY KEY, attempts INTEGER NOT NULL, "
                     "error TEXT, last_at TEXT NOT NULL)")
        conn.execute("INSERT INTO migration_failures VALUES (?, 1, ?, ?) ON CONFLICT(name) DO UPDATE SET "
                     "attempts = attempts + 1, error = excluded.error, last_at = excluded.last_at", (name, error[:500], now()))
    except DBError:                    # a read-only or full disk: the raised error still says what happened
        pass


def migrate(conn: sqlite3.Connection) -> list[str]:
    """Apply any migrations/*.sql not yet recorded. Returns names applied.

    Read-only when the database is current: no write statement runs, so opening KBOS (`kbos mcp`, any CLI command)
    never waits on the write lock while a sync or import is writing. Each migration runs under the write lock and is
    re-checked once the lock is held, so two processes starting after an update never apply the same one twice; a
    failing one is rolled back whole, recorded, and raised as MigrationFailed."""
    files = _migration_files()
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
        conn.execute("BEGIN IMMEDIATE")              # one migrator at a time; the other waits (busy_timeout)
        try:
            if conn.execute("SELECT 1 FROM schema_migrations WHERE name=?", (f.name,)).fetchone():
                conn.execute("COMMIT")               # another process applied it while this one waited
                continue
            for stmt in _statements(sql):
                conn.execute(stmt)
            conn.execute("INSERT INTO schema_migrations VALUES (?, ?)", (f.name, now()))
            conn.execute("COMMIT")
        except DBError as exc:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            _record_failure(conn, f.name, str(exc))
            raise MigrationFailed(f"migration {f.name} failed and was rolled back: {exc}. Your data is as it was before "
                                  "it. Run `kbos doctor` for the fix, then `kbos up --restart`.") from exc
        applied.append(f.name)
    return applied


def copy_before_migrate(path: Path | str, data_dir: Path | str) -> Path | None:
    """Before a start applies new migrations, keep a copy of the database as it was (data/backups/pre-migrate-*.sqlite).
    None when nothing is pending, the file doesn't exist yet, or there isn't room for a copy."""
    import shutil
    db = Path(path)
    if str(path) == ":memory:" or not db.is_file():
        return None
    conn = open_file(db)
    try:
        if not pending_migrations(conn):
            return None
    finally:
        conn.close()
    dest_dir = Path(data_dir) / "backups"
    dest_dir.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(dest_dir).free < db.stat().st_size * 1.2:
        return None
    dest = dest_dir / f"pre-migrate-{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}.sqlite"
    # Written under a .partial name and renamed only once whole: a start stopped mid-copy (a big file takes minutes)
    # used to leave a pre-migrate-*.sqlite with an empty first page that looked like a backup and could not be opened.
    part = dest.with_name(dest.name + ".partial")
    for old in dest_dir.glob("pre-migrate-*.sqlite.partial*"):   # an earlier start's unfinished copy is no backup
        old.unlink(missing_ok=True)
    # The backup API copies pages in file order; VACUUM INTO rebuilds by table and crawls on a big file on a hard disk
    conn = open_file(db)                            # an encrypted database's copy stays encrypted (M62)
    try:
        backup_file(conn, part)
    finally:
        conn.close()
    os.replace(part, dest)
    return dest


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
    except DBOperationalError:                        # before migration 0025
        try:
            conn.execute("INSERT INTO events (run_id, task_id, type, stage, message, data, created_at) VALUES (?,?,?,?,?,?,?)", args)
        except DBError:
            pass
    except DBError:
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
