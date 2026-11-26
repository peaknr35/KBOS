"""The owner summary (M73 part 5): rewritten in code, stale lines retired to the day's log (never just deleted), a
snapshot before each rewrite, a hand edit never written over, and old counters fading only when asked."""

from __future__ import annotations

import pytest

from kbos.memory.reports import owner_summary as O
from kbos.storage import now


@pytest.fixture()
def svc(tmp_path, monkeypatch):
    from kbos.config import load_settings
    from kbos.services import Services
    monkeypatch.setenv("KBOS_PATHS__DATA_DIR", str(tmp_path / "data"))
    return Services(load_settings())


def _thread(svc, mid, text):
    t = now()
    svc.db.conn.execute("INSERT INTO memories(id, kind, content, norm, status, created_at, updated_at) "
                        "VALUES (?, 'thread', ?, ?, 'active', ?, ?)", (mid, text, text.lower(), t, t))


def test_a_line_that_no_longer_holds_is_retired_to_the_log(svc):
    _thread(svc, "t1", "pick a printer for the Harbor office")
    r1 = O.rewrite(svc)
    assert "pick a printer" in open(r1["written"], encoding="utf-8").read() and r1["snapshot"] is None
    svc.db.conn.execute("UPDATE memories SET status='closed' WHERE id='t1'")
    _thread(svc, "t2", "renew the Northwind contract")
    r2 = O.rewrite(svc)
    text = open(r2["written"], encoding="utf-8").read()
    assert "renew the Northwind" in text and "pick a printer" not in text
    assert r2["retired"] == ["- pick a printer for the Harbor office"] and r2["snapshot"]
    from kbos.memory.reports.daily_log import build
    assert "retired from your summary: pick a printer" in build(svc)[1]


def test_a_hand_edit_is_held_not_written_over(svc):
    r1 = O.rewrite(svc)
    path = r1["written"]
    with open(path, "a", encoding="utf-8") as f:
        f.write("- my own note\n")
    r2 = O.rewrite(svc)
    assert r2.get("held") and "my own note" in open(path, encoding="utf-8").read()


def test_once_a_day(svc):
    assert O.rewrite_if_due(svc) is not None
    assert O.rewrite_if_due(svc) is None


def test_old_counters_fade_only_when_asked(svc):
    t = now()
    svc.db.conn.execute("INSERT INTO memories(id, kind, content, norm, status, created_at, updated_at, helped, hurt) "
                        "VALUES ('m1','fact','x','x','active',?,?,4,3)", (t, t))
    O.rewrite(svc)
    assert tuple(svc.db.conn.execute("SELECT helped, hurt FROM memories WHERE id='m1'").fetchone()) == (4, 3)
    assert O.fade_counters(svc.db.conn) == 1
    assert tuple(svc.db.conn.execute("SELECT helped, hurt FROM memories WHERE id='m1'").fetchone()) == (2, 1)
