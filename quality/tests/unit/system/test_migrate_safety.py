"""Migrations: one migrator at a time, a failing one rolled back whole and recorded, statements split like SQLite."""

import threading

import pytest

from kbos.storage import db as dbmod
from kbos.storage.db import MigrationFailed, _statements, connect, migrate


class _Fake:
    def __init__(self, name, sql):
        self.name, self._sql = name, sql

    def read_text(self, encoding="utf-8"):
        return self._sql


def test_statements_respect_strings_comments_and_trigger_bodies():
    sql = """-- a comment; with a semicolon
CREATE TABLE a (x TEXT DEFAULT 'one;two');
CREATE TRIGGER t AFTER INSERT ON a BEGIN
  UPDATE a SET x = 'y;z' WHERE rowid = new.rowid;
END;
INSERT INTO a VALUES ('k'); INSERT INTO a VALUES ('l');
-- trailing note"""
    stmts = list(_statements(sql))
    assert len(stmts) == 4
    assert stmts[1].startswith("CREATE TRIGGER") and stmts[1].rstrip().endswith("END;")


def test_a_failing_migration_is_rolled_back_and_recorded(tmp_path, monkeypatch):
    path = tmp_path / "k.sqlite"
    conn = connect(path)
    migrate(conn)
    real = dbmod._migration_files()
    bad = _Fake("9999_bad.sql", "CREATE TABLE half_done (a);\nSELECT no_such_function();")
    monkeypatch.setattr(dbmod, "_migration_files", lambda: real + [bad])
    for attempt in (1, 2):
        with pytest.raises(MigrationFailed, match="rolled back"):
            migrate(conn)
        assert not conn.in_transaction
        assert conn.execute("SELECT 1 FROM sqlite_master WHERE name='half_done'").fetchone() is None
        assert conn.execute("SELECT attempts FROM migration_failures WHERE name='9999_bad.sql'").fetchone()[0] == attempt
    assert conn.execute("SELECT 1 FROM schema_migrations WHERE name='9999_bad.sql'").fetchone() is None


def test_two_processes_migrating_at_once_apply_each_migration_once(tmp_path):
    path = tmp_path / "k.sqlite"
    errors, barrier = [], threading.Barrier(3)

    def start():
        try:
            c = connect(path)
            barrier.wait()
            migrate(c)
            c.close()
        except Exception as e:  # noqa: BLE001
            errors.append(e)
            barrier.abort()              # free the others now: one failure fails the test in seconds, not 60 s a thread
    threads = [threading.Thread(target=start) for _ in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(60)
    assert errors == []
    c = connect(path)
    n = c.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0]
    assert n == len(dbmod._migration_files())


def test_three_processes_opening_a_new_database_at_once(tmp_path):
    """Switching a brand-new file to WAL needs it alone; three openers at the same instant used to get
    "database is locked" at once (busy_timeout doesn't cover a journal-mode change)."""
    for attempt in range(8):
        path = tmp_path / f"new-{attempt}.sqlite"
        errors, barrier = [], threading.Barrier(3, timeout=30)

        def start():
            try:
                barrier.wait()           # line up before connect, so the three opens really overlap
                c = connect(path)
                assert c.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
                c.close()
            except Exception as e:  # noqa: BLE001
                errors.append(e)
        threads = [threading.Thread(target=start) for _ in range(3)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(60)
        assert errors == [], f"attempt {attempt}: {errors}"


def test_copy_before_migrate_only_when_something_is_pending(tmp_path):
    path = tmp_path / "k.sqlite"
    conn = connect(path)
    migrate(conn)
    assert dbmod.copy_before_migrate(path, tmp_path) is None              # current: no copy
    last = conn.execute("SELECT name FROM schema_migrations ORDER BY name DESC LIMIT 1").fetchone()[0]
    conn.execute("DELETE FROM schema_migrations WHERE name=?", (last,))
    conn.close()
    kept = dbmod.copy_before_migrate(path, tmp_path)
    assert kept is not None and kept.exists() and kept.parent.name == "backups"
