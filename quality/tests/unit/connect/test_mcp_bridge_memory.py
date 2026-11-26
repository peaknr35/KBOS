"""The stdio MCP bridge (one per AI window) must not hold the search vectors while idle, nor outlive its window."""

import sqlite3
import subprocess
import sys
import time

import numpy as np

from kbos.providers import embeddings as emb


def _db(tmp_path):
    conn = sqlite3.connect(tmp_path / "v.sqlite")
    conn.execute("CREATE TABLE embeddings (chunk_id TEXT, model TEXT, vector BLOB)")
    v = np.ones(4, dtype=np.float16).tobytes()
    conn.executemany("INSERT INTO embeddings VALUES (?, 'm', ?)", [(f"c{i}", v) for i in range(3)])
    conn.commit()
    return conn


def test_idle_vectors_are_freed_and_read_again(tmp_path):
    emb._INDEX.clear()
    conn = _db(tmp_path)
    ids, _ = emb._matrix(conn, "embeddings", "chunk_id", "m")
    assert len(ids) == 3 and emb._INDEX
    assert emb.drop_idle_vectors(3600) is False          # used just now: kept
    emb._LAST_USE[0] = time.monotonic() - 7200
    assert emb.drop_idle_vectors(3600) is True and not emb._INDEX
    ids, _ = emb._matrix(conn, "embeddings", "chunk_id", "m")   # the next search reads them again
    assert len(ids) == 3
    emb._INDEX.clear()


def test_bridge_does_not_warm_vectors_at_start():
    import inspect
    from kbos import mcp
    src = inspect.getsource(mcp.serve_stdio)
    assert "warm" not in src.replace("doesn't warm", "")


def test_bridge_exits_when_its_window_closes(tmp_path, monkeypatch):
    # Stand-in for a window that opens the bridge and closes: stdin ends, the process must be gone even though a
    # non-daemon thread is still running.
    script = tmp_path / "bridge.py"
    script.write_text(
        "import threading, time\n"
        "import kbos.mcp as m\n"
        "class S:\n"
        "    def run(self, how):\n"
        "        threading.Thread(target=time.sleep, args=(60,)).start()\n"
        "        import sys; sys.stdin.read()\n"
        "m.build_server = lambda svc: S()\n"
        "m.serve_stdio(object())\n")
    p = subprocess.Popen([sys.executable, str(script)], stdin=subprocess.PIPE)
    p.stdin.close()
    assert p.wait(timeout=30) == 0
