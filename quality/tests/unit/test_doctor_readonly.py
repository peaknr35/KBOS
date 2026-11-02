"""kbos doctor reports the database as it is (never migrates it) and never ends in a traceback."""

from types import SimpleNamespace

from kbos.cli import doctor
from kbos.storage import Database


def _settings(tmp_path):
    return SimpleNamespace(db_path=tmp_path / "k.sqlite", data_dir=tmp_path)


def test_schema_check_reports_pending_without_applying(tmp_path):
    s = _settings(tmp_path)
    db = Database(s.db_path)
    last = db.conn.execute("SELECT name FROM schema_migrations ORDER BY name DESC LIMIT 1").fetchone()[0]
    db.conn.execute("DELETE FROM schema_migrations WHERE name=?", (last,))     # as if the code just got a new migration
    before = db.conn.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0]
    db.close()
    r = doctor.Report()
    doctor._schema(r, s)
    rows = {name: (level, detail) for level, name, detail, _ in r.rows}
    assert rows["schema"][0] == doctor.WARN and "not applied yet" in rows["schema"][1]
    assert rows["integrity"][0] == doctor.OK
    check = Database.__new__(Database)                                          # read the file directly: no migrate
    import sqlite3
    con = sqlite3.connect(s.db_path)
    assert con.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0] == before
    con.close()
    del check


def test_schema_check_flags_a_database_newer_than_the_code(tmp_path):
    s = _settings(tmp_path)
    db = Database(s.db_path)
    db.conn.execute("INSERT INTO schema_migrations VALUES ('9999_from_the_future.sql', '2026-01-01')")
    db.close()
    r = doctor.Report()
    doctor._schema(r, s)
    level, _, detail, _ = next(x for x in r.rows if x[1] == "schema")
    assert level == doctor.WARN and "newer than this code" in detail


def test_schema_check_lists_a_failing_migration(tmp_path):
    s = _settings(tmp_path)
    db = Database(s.db_path)
    db.conn.execute("CREATE TABLE migration_failures (name TEXT PRIMARY KEY, attempts INTEGER NOT NULL, error TEXT, "
                    "last_at TEXT NOT NULL)")
    db.conn.execute("INSERT INTO migration_failures VALUES ('9998_x.sql', 3, 'disk I/O error', '2026-01-01')")
    db.close()
    r = doctor.Report()
    doctor._schema(r, s)
    assert any(x[0] == doctor.FAIL and x[1] == "migration" and "3 time" in x[2] for x in r.rows)


def test_a_check_that_raises_becomes_a_fail_row(capsys):
    r = doctor.Report()

    def broken(rep, s):
        raise ValueError("boom")
    doctor._guarded(r, "something", broken, None)
    assert r.rows == [(doctor.FAIL, "something", "the check itself failed: boom", "see docs/operations/troubleshooting.md")]


def test_unreadable_settings_is_a_fail_row(monkeypatch):
    def bad(rep):
        raise ValueError("Expected '=' after a key (at line 3, column 7)")
    monkeypatch.setattr(doctor, "_files", bad)
    r = doctor.Report()
    assert doctor._load(r) is None
    assert r.rows[0][0] == doctor.FAIL and "line 3" in r.rows[0][2]


def test_queued_work_with_no_worker_is_flagged(tmp_path):
    s = _settings(tmp_path)
    db = Database(s.db_path)
    old = "2026-01-01T00:00:00+00:00"
    db.conn.execute("INSERT INTO runs (id, goal, status, created_at, updated_at) VALUES ('run_1', 'g', 'running', ?, ?)",
                    (old, old)) if _has_runs_min(db) else None
    db.conn.execute("INSERT INTO tasks (id, run_id, role, title, status, created_at, updated_at) "
                    "VALUES ('t1', 'run_1', 'researcher', 'x', 'queued', ?, ?)", (old, old))
    db.close()
    r = doctor.Report()
    doctor._queue(r, s, server_up=False)
    assert any(x[1] == "queued work" and x[0] == doctor.WARN for x in r.rows)
    r2 = doctor.Report()
    doctor._queue(r2, s, server_up=True)
    assert not any(x[1] == "queued work" for x in r2.rows)


def _has_runs_min(db) -> bool:
    db.conn.execute("PRAGMA foreign_keys = OFF")          # the task row is what doctor reads; its run can stay minimal
    return False
