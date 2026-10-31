"""The owner model (M38): changes are only proposed, each with evidence; only approved ones form the model; the
change log can't be deleted; approved preferences decide recall's always-on preferences; a line whose evidence is
gone is proposed for removal."""

from __future__ import annotations

import sqlite3

import pytest

from kbos.memory.semantic import owner_model as OM


def test_a_change_needs_evidence(services):
    with pytest.raises(OM.OwnerModelError, match="evidence"):
        OM.propose(services.db.conn, "preferences", "Short answers, bullets first", [])
    with pytest.raises(OM.OwnerModelError, match="section"):
        OM.propose(services.db.conn, "mood", "x x x x", ["mem_1"])


def test_only_approved_changes_form_the_model(services):
    conn = services.db.conn
    a = OM.propose(conn, "standing_decisions", "One database: SQLite", ["dec_1"])
    b = OM.propose(conn, "checks", "Every number has a source", ["card_1", "card_2", "card_3"])
    assert OM.propose(conn, "checks", "every number  has a source", ["card_9"]) is None      # the same line once
    assert OM.model(conn)["checks"] == []
    OM.decide(services, a["id"], True)
    OM.decide(services, b["id"], False)
    m = OM.model(conn)
    assert [x["text"] for x in m["standing_decisions"]] == ["One database: SQLite"] and m["checks"] == []
    with pytest.raises(OM.OwnerModelError, match="already"):
        OM.decide(services, a["id"], True)
    with pytest.raises(sqlite3.DatabaseError, match="append-only"):
        conn.execute("DELETE FROM owner_model_changes")
    assert "One database: SQLite" in OM.render(conn) and "| rejected |" in OM.render(conn)
    assert (OM.export(services)).read_text(encoding="utf-8").startswith("# Owner model")


def test_reflect_proposes_from_evidence_and_recall_uses_the_approved_preferences(services):
    mem = services.memory
    for i in range(5):
        mem.remember(f"Remember that I prefer report style number {i} with tables", kind="preference")
    keep = services.db.conn.execute("SELECT id, content FROM memories WHERE kind='preference' ORDER BY created_at LIMIT 1").fetchone()
    r = OM.reflect(services)
    prefs = [c for c in r["proposed"] if c["section"] == "preferences"]
    assert prefs and all(c["evidence"] and c["status"] == "proposed" for c in prefs)
    chosen = next(c for c in prefs if keep["id"] in c["evidence"])
    OM.decide(services, chosen["id"], True)
    assert OM.preference_memory_ids(services.db.conn) == [keep["id"]]
    packet = mem.recall("what's the weather like on mars")                   # unrelated: only the always-on floor
    assert keep["id"] in packet.ids
    mem.forget(keep["id"])
    gone = [c for c in OM.reflect(services)["proposed"] if c["action"] == "remove"]
    assert gone and gone[0]["text"] == chosen["text"]
