from kbos.storage import Database


def test_migrations_apply_once(tmp_path):
    db = Database(tmp_path / "k.sqlite")
    tables = {r[0] for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"memories", "runs", "tasks", "events", "documents", "chunks", "eval_results"} <= tables
    db2 = Database(tmp_path / "k.sqlite")  # second open applies nothing new
    n = db2.conn.execute("SELECT COUNT(*) FROM schema_migrations").fetchone()[0]
    from pathlib import Path
    import kbos.storage.migrations as m
    assert n == len(list(Path(m.__file__).parent.glob("*.sql")))   # every migration, each applied exactly once


def test_opening_a_current_database_never_waits_for_the_write_lock(tmp_path):
    import sqlite3
    import time
    Database(tmp_path / "k.sqlite")                          # create + migrate
    writer = sqlite3.connect(tmp_path / "k.sqlite", timeout=1, isolation_level=None)
    writer.execute("BEGIN IMMEDIATE")                         # e.g. a sync holding the write lock
    t = time.time()
    db = Database(tmp_path / "k.sqlite")
    db.conn.execute("SELECT COUNT(*) FROM memories").fetchone()
    writer.execute("ROLLBACK")
    assert time.time() - t < 1.5                              # kbos mcp / any CLI starts at once
