"""Memory you can trust (M22): claims need your voice, board results never vouch, synapses learn from use not from
retrieval, unused synapses fade, scopes keep projects apart, and non-English messages still get remembered."""

from __future__ import annotations

import json

from kbos.memory.semantic import claims
from kbos.memory.metamemory.admission import non_english, trust_for
from kbos.memory.loop.consolidate import candidate_pairs, decay


def two_ai_voices(m):
    a = m.remember("The user prefers dark mode in VS Code and Cursor", kind="preference", source=("perplexity", "e1"))
    b = m.remember("The user turns on dark mode in VS Code, Cursor and the terminal", kind="preference", source=("claude", "e2"))
    return a, b


def statuses(conn):
    return [r[0] for r in conn.execute("SELECT status FROM claims WHERE status != 'superseded'")]


def test_ai_only_claims_wait_for_you_and_your_word_approves(services):
    m = services.memory
    a, b = two_ai_voices(m)
    m.build_claims()
    assert statuses(services.db.conn) == ["needs_review"]
    reason = services.db.conn.execute("SELECT reason FROM claims").fetchone()[0]
    assert "only AI-written sources" in reason
    m.set_trust(a.memory_id, "high")                     # you vouch for one of them
    m.build_claims()
    assert "approved" in statuses(services.db.conn)


def test_claims_approved_before_the_rule_go_back_to_review_but_yours_stay(services):
    m = services.memory
    a, b = two_ai_voices(m)
    m.build_claims()
    conn = services.db.conn
    cid = conn.execute("SELECT id FROM claims").fetchone()[0]
    conn.execute("UPDATE claims SET status='approved', reason='2 independent sources agree' WHERE id=?", (cid,))   # the old gate
    assert claims.approve_pass(conn)["demoted"] == 1 and statuses(conn) == ["needs_review"]
    claims.set_status(conn, cid, "approved")                                       # you approve it yourself
    assert claims.approve_pass(conn)["demoted"] == 0 and statuses(conn) == ["approved"]


def test_board_results_are_low_trust(services):
    assert trust_for("board") == "low"
    card = services.board.add("Book the venue", brief="Cedar room")
    card = services.board.move(card["id"], "done")
    assert services.memory.get(card["memory_id"])["trust"] == "low"


def test_only_matched_memories_wire_together(services):
    m = services.memory
    pinned = m.remember("I prefer answers in British English", kind="preference", pinned=True).memory_id
    a = m.remember("The steering group meets on the first Monday", kind="fact").memory_id
    b = m.remember("The steering group charter lives in the shared drive", kind="fact").memory_id
    p = m.recall("steering group")
    assert set(p.matched_ids) >= {a, b} and pinned not in p.matched_ids and pinned in p.ids
    m.mark_recalled(p.ids, matched=p.matched_ids)                           # co-retrieval alone teaches nothing (M29)
    assert services.db.conn.execute("SELECT COUNT(*) FROM associations").fetchone()[0] == 0
    m.learn_from_outcome(p.matched_ids, good=True)                          # a good outcome wires only what was used
    pairs = {tuple(r) for r in services.db.conn.execute("SELECT a, b FROM associations")}
    assert tuple(sorted((a, b))) in pairs
    assert not any(pinned in pair for pair in pairs)                        # no hubs from always-included memories
    before = services.db.conn.execute("SELECT SUM(weight) FROM associations").fetchone()[0]
    m.learn_from_outcome(p.matched_ids, good=False, reason="wrong date")    # a bad one weakens it and marks the memories
    assert services.db.conn.execute("SELECT SUM(weight) FROM associations").fetchone()[0] < before
    hurt = services.db.conn.execute("SELECT hurt, helped, stale_reason FROM memories WHERE id=?", (a,)).fetchone()
    assert tuple(hurt) == (1, 1, "wrong date")


async def test_abstained_answers_strengthen_nothing(services):
    from kbos.knowledge.answer import answer_stream
    m = services.memory
    m.remember("The steering group meets on the first Monday", kind="fact")
    m.remember("The steering group charter lives in the shared drive", kind="fact")
    async for _ in answer_stream(services, "when does the steering group meet?", use_web=False):   # no notes → abstains
        pass
    assert services.db.conn.execute("SELECT COUNT(*) FROM associations").fetchone()[0] == 0


def test_unused_synapses_fade_and_the_weakest_go(services):
    conn = services.db.conn
    m = services.memory
    ids = [m.remember(t, kind="fact").memory_id for t in ("alpha one fact", "beta two fact", "gamma three fact")]
    old = "2026-01-01T00:00:00+00:00"
    conn.execute("INSERT INTO associations (a, b, weight, reason, created_at, updated_at) VALUES (?,?,?,?,?,?)",
                 (ids[0], ids[1], 0.5, "recalled together", old, old))
    conn.execute("INSERT INTO associations (a, b, weight, reason, created_at, updated_at) VALUES (?,?,?,?,?,?)",
                 (ids[1], ids[2], 0.052, "recalled together", old, old))
    r = decay(conn, today="2026-10-28")
    assert r == {"decayed": 2, "pruned": 1}
    assert conn.execute("SELECT weight FROM associations").fetchone()[0] == 0.45
    assert decay(conn, today="2026-10-28") == {"decayed": 0, "pruned": 0}      # at most once a day


def test_inverted_index_finds_the_same_pairs():
    kw = {"a": {"steering", "group", "monday"}, "b": {"steering", "group", "charter"}, "c": {"lunch", "sandwich"},
          "d": {"steering", "lunch"}}
    assert set(candidate_pairs(kw)) == {("a", "b")}


def test_scopes_keep_clients_apart(services):
    m = services.memory
    acme = m.remember("Acme's invoices are due on the 5th", kind="fact", scope="client:acme").memory_id
    glob = m.remember("I invoice in euros", kind="fact").memory_id
    assert acme not in m.recall("invoices due").ids and glob in m.recall("invoices due").ids
    assert acme in m.recall("invoices due", scope="client:acme").ids
    assert acme not in m.recall("invoices due", scope="client:globex").ids
    assert m.remember("x", scope="anything goes").action == "reject"
    m.remember("Acme's invoices are paid by bank transfer on the 5th", kind="fact", scope="client:acme")
    m.build_claims()
    srcs = [json.loads(r[0]) for r in services.db.conn.execute("SELECT source_ids FROM claims")]
    assert not any(acme in s for s in srcs)                                # claims are global: scoped memories stay raw


def test_board_cards_run_in_their_project_scope(services):
    card = services.board.add("Harbor tier wall", brief="What is the tier wall?\nConstraints:\n- notes only",
                              done_when="explained with a cited note", project="Harbor")
    spec = services.board.spec_for(services.board.get(card["id"]))
    from kbos.runtime.schemas import parse_spec
    assert parse_spec(spec)["scope"] == "project:Harbor"


def test_non_english_detection():
    assert non_english("Prefiero informes cortos con viñetas, siempre")
    assert non_english("Ich bevorzuge kurze Berichte mit Aufzählungspunkten")
    assert non_english("እኔ አጭር ሪፖርቶችን እመርጣለሁ")
    assert not non_english("I prefer short bullet-point reports")
    assert not non_english("ok")


def test_non_english_messages_are_classified_by_the_cheap_model(services, monkeypatch):
    from kbos.providers.base import Completion

    class Fake:
        name = "fake"

        async def complete(self, req):
            return Completion(json.dumps({"keep": True, "kind": "preference"}), "fake", "f", 10, 5, 1, 0.0)
    services.memory.llm = lambda: Fake()
    ds = services.memory.observe("Prefiero informes cortos con viñetas, siempre.")
    assert ds and ds[0].action == "accept" and ds[0].kind == "preference"
    services.settings.memory.llm_admission = "off"
    assert services.memory.observe("Ich bevorzuge kurze Berichte mit Aufzählungspunkten.") == []
