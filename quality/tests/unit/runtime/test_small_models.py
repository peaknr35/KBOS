"""M52: the decision log, outcomes from what you do, prompt-group scores, and small models only with proof."""

from __future__ import annotations

import asyncio

from kbos.evals.runner import gate, group_scores
from kbos.knowledge.answer import answer_stream
from kbos.lab import judgments as J
from kbos.lab import small


def _ask(svc, q, notes="auto"):
    async def go():
        return [ev async for ev in answer_stream(svc, q, use_web=False, notes=notes)]
    return asyncio.run(go())


def test_search_my_notes_marks_the_intent_wrong(services):
    _ask(services, "What is photosynthesis?")
    rows = services.db.conn.execute("SELECT label, outcome FROM judgments WHERE task='intent'").fetchall()
    assert [tuple(r) for r in rows] == [("learn", None)]
    _ask(services, "What is photosynthesis?", notes="always")            # the "Search my notes" button
    labelled = J.labelled(services.db.conn, "intent")
    assert labelled[0]["outcome"] == "wrong" and labelled[0]["truth"] == "mine"


def test_thumbs_up_marks_it_right(services):
    from kbos.memory.episodic.feedback import give
    done = _ask(services, "Hiii")[-1]
    give(services, done["answer_id"], "good")
    assert J.labelled(services.db.conn, "intent")[0]["truth"] == "chat"


def test_secrets_never_become_training_data(services):
    assert J.record(services.db.conn, "intent", "my key is sk-ant-api03-" + "x" * 40, "mine") is None


def test_memory_gate_decisions_get_outcomes(services):
    conn = services.db.conn
    jid = J.record(conn, "memory_gate", "I prefer short answers", "preference", ref="mem_x")
    assert jid and J.mark(conn, ref="mem_x", right=True) == 1
    assert J.labelled(conn, "memory_gate")[0]["truth"] == "preference"


def _labels(conn, n, rules_right_every=2):
    for i in range(n):
        J.record(conn, "intent", f"question number {i} about things", "learn", ref=f"a{i}")
        right = i % rules_right_every == 0
        J.mark(conn, ref=f"a{i}", right=right, correct_label=None if right else "mine")


def test_promotion_needs_enough_labels(services):
    r = asyncio.run(small.evaluate(services, "intent", "stub/stub-1"))
    assert not r["ready"] and "needs 20" in r["why"]


def test_a_model_only_wins_when_clearly_better(services, monkeypatch):
    _labels(services.db.conn, 160, rules_right_every=4)   # the rules are right a quarter of the time
    async def always_mine(svc, task, text, ref, shots):
        return "mine", 50
    monkeypatch.setattr(small, "ask_model", always_mine)
    r = asyncio.run(small.evaluate(services, "intent", "stub/stub-1"))
    assert r["ready"] and r["model_acc"] > r["rules"] and r["wins"]

    async def always_learn(svc, task, text, ref, shots):
        return "learn", 50
    monkeypatch.setattr(small, "ask_model", always_learn)
    assert not asyncio.run(small.evaluate(services, "intent", "stub/stub-1"))["wins"]   # no better than the rules


def test_the_gate_catches_a_changed_prompt_group_that_got_worse():
    base = {"id": "b", "summary": {"prompt_parts": {"chat": "old"}},
            "results": [{"case_id": "c1", "area": "chat", "passed": 1}, {"case_id": "c2", "area": "chat", "passed": 1}]}
    now = {"summary": {"prompt_parts": {"chat": "new"}},
           "results": [{"case_id": "c1", "area": "chat", "passed": 1}, {"case_id": "c2", "area": "chat", "passed": 0}]}
    problems = gate(now, base)
    assert any("chat prompts changed" in p for p in problems)
    assert group_scores(now["results"])["chat"]["pass_rate"] == 0.5
