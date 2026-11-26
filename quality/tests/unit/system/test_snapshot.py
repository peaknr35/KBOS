"""api/snapshot.py: exact while fast; once slow, the last snapshot is served at once and refreshed in the background."""

from __future__ import annotations

import time

from kbos.api import snapshot as snap


def test_fast_compute_is_exact_every_time(tmp_path):
    n = iter(range(100))
    s = snap.Snapshot("t", lambda svc: {"n": next(n)}, tmp_path)
    assert [s.get(None)["n"] for _ in range(3)] == [0, 1, 2]
    assert not (tmp_path / "t.json").exists()


def test_slow_compute_serves_last_snapshot_then_refreshes(tmp_path, monkeypatch):
    monkeypatch.setattr(snap, "SLOW_S", 0.05)
    monkeypatch.setattr(snap, "MAX_AGE_S", -1.0)  # always due (Windows' clock can read the same time twice)
    monkeypatch.setattr(snap, "REFRESH_FACTOR", -1)
    n = iter(range(100))

    def slow(svc):
        time.sleep(0.1)
        return {"n": next(n)}

    s = snap.Snapshot("t", slow, tmp_path)
    assert s.get(None)["n"] == 0                      # first compute: nothing to show yet, so it waits
    t = time.time()
    assert s.get(None)["n"] == 0                      # slow now: the old value comes back at once…
    assert time.time() - t < 0.05
    s._thread.join()
    assert s.get(None)["n"] == 1                      # …and the background refresh lands for the next request
    s._thread.join()

    again = snap.Snapshot("t", slow, tmp_path)        # a restart serves the saved snapshot immediately
    assert again.slow and again.value["n"] >= 1 and again.took >= 0.1


def test_refresh_waits_longer_after_a_long_count(tmp_path):
    s = snap.Snapshot("t", lambda svc: {"n": 1}, tmp_path)
    s.value, s.slow, s.took, s.at = {"n": 0}, True, 300.0, time.time() - 600   # 10 min old, count took 5 min
    assert s.get(None)["n"] == 0 and s._thread is None                         # not stale yet: no rerun
