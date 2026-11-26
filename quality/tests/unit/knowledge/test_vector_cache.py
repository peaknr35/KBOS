"""The in-memory vector matrix behind semantic search: one per database file (shared by threads/connections),
topped up with new rows, replaced rows overwritten in place, rebuilt after deletes, always equal to a fresh read."""

from __future__ import annotations

import sqlite3
import threading

import numpy as np

from kbos.providers import embeddings as E

MODEL = "test/vec@4"


def _db(tmp_path):
    path = tmp_path / "v.sqlite"
    c = sqlite3.connect(path, isolation_level=None, check_same_thread=False)
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("CREATE TABLE memory_embeddings (memory_id TEXT PRIMARY KEY, model TEXT NOT NULL, dim INTEGER NOT NULL, vector BLOB NOT NULL)")
    return path, c


def _put(c, mid: str, v: list[float]) -> None:
    c.execute("INSERT OR REPLACE INTO memory_embeddings VALUES (?,?,?,?)", (mid, MODEL, 4, np.asarray(v, dtype=np.float16).tobytes()))


def _fresh(c) -> dict[str, list[float]]:
    return {i: np.frombuffer(b, dtype=np.float16).tolist() for i, b in c.execute("SELECT memory_id, vector FROM memory_embeddings WHERE model=?", (MODEL,))}


def _cached(c) -> dict[str, list[float]]:
    ids, mat = E._matrix(c, "memory_embeddings", "memory_id", MODEL)
    assert len(ids) == len(mat)
    return {i: mat[j].tolist() for j, i in enumerate(ids)}


def test_one_shared_matrix_per_database_file(tmp_path):
    E._INDEX.clear()
    path, w = _db(tmp_path)
    for k in range(5):
        _put(w, f"m{k}", [k, 0, 0, 1])
    a = sqlite3.connect(path, check_same_thread=False)
    b = sqlite3.connect(path, check_same_thread=False)
    ids_a, mat_a = E._matrix(a, "memory_embeddings", "memory_id", MODEL)
    ids_b, mat_b = E._matrix(b, "memory_embeddings", "memory_id", MODEL)
    assert ids_a is ids_b and np.shares_memory(mat_a, mat_b)     # one copy, not one per connection
    assert len(E._INDEX) == 1


def test_new_rows_are_added_without_a_full_reload(tmp_path, monkeypatch):
    E._INDEX.clear()
    _, c = _db(tmp_path)
    for k in range(3):
        _put(c, f"m{k}", [k, 1, 0, 0])
    _cached(c)
    buf_before = next(iter(E._INDEX.values()))["buf"]
    _put(c, "m3", [9, 9, 9, 9])
    assert _cached(c) == _fresh(c)
    assert next(iter(E._INDEX.values()))["buf"] is buf_before    # topped up in its spare room


def test_saved_again_is_overwritten_not_duplicated(tmp_path):
    E._INDEX.clear()
    _, c = _db(tmp_path)
    _put(c, "a", [1, 0, 0, 0])
    _put(c, "b", [0, 1, 0, 0])
    _cached(c)
    _put(c, "a", [0, 0, 1, 0])           # INSERT OR REPLACE: new rowid, same id
    got = _cached(c)
    assert got == _fresh(c) and len(got) == 2


def test_deleted_rows_rebuild_and_still_match(tmp_path):
    E._INDEX.clear()
    _, c = _db(tmp_path)
    for k in range(4):
        _put(c, f"m{k}", [k, 0, 1, 0])
    _cached(c)
    c.execute("DELETE FROM memory_embeddings WHERE memory_id='m1'")
    assert _cached(c) == _fresh(c)
    c.execute("DELETE FROM memory_embeddings WHERE memory_id='m3'")
    _put(c, "m9", [1, 1, 1, 1])          # a delete and an insert together: same count, higher rowid
    assert _cached(c) == _fresh(c)


def test_many_threads_build_it_once(tmp_path, monkeypatch):
    E._INDEX.clear()
    path, c = _db(tmp_path)
    for k in range(200):
        _put(c, f"m{k}", [k % 7, 1, 0, 0])
    builds = []
    real_add = E._add
    monkeypatch.setattr(E, "_add", lambda cache, rows: (builds.append(len(rows)), real_add(cache, rows)))
    out = []

    def worker():
        conn = sqlite3.connect(path, check_same_thread=False)      # each thread its own connection, as in the server
        out.append(len(E._matrix(conn, "memory_embeddings", "memory_id", MODEL)[0]))

    ts = [threading.Thread(target=worker) for _ in range(8)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert out == [200] * 8 and builds == [200]
