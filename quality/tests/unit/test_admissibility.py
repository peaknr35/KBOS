"""Memory that fits the question (M32): replaced facts stay stored but are used only for questions about the past,
memories out of force or from another scope are left out with the reason, and lessons check when they apply."""

from __future__ import annotations

from kbos.memory.procedural import lessons as L
from kbos.memory.retrieval.recall import wants_history


def test_a_replaced_fact_answers_history_questions_only(services):
    m = services.memory
    old = m.remember("The weekend callout fee is 150 dollars", kind="fact").memory_id
    new = m.correct(old, "The weekend callout fee is 180 dollars").memory_id
    now = m.recall("what is the weekend callout fee")
    assert new in now.ids and old not in now.ids and {"id": old, "reason": "superseded"} in now.excluded
    then = m.recall("what was the weekend callout fee before")
    assert then.history and old in then.ids and new in then.ids
    assert "OLD" in then.text and "180" in then.text
    assert old not in then.matched_ids                       # an old value never earns credit as a current match
    assert wants_history("how has the price changed?") and not wants_history("what is the price?")


def test_out_of_force_and_other_scope_memories_are_excluded_with_why(services):
    m = services.memory
    exp = m.remember("The spring promo code is BLOOM10", kind="fact").memory_id
    m.set_validity(exp, valid_until="2020-05-31")
    later = m.remember("The winter promo code is FROST20", kind="fact").memory_id
    m.set_validity(later, valid_from="2999-12-01")
    m.remember("The acme promo code is ACME5", kind="fact", scope="client:acme")
    p = m.recall("which promo code")
    reasons = {x["reason"] for x in p.excluded}
    assert {"expired", "not_yet", "scope"} <= reasons and not p.matched_ids
    past = m.recall("which promo code did we use before")
    assert exp in past.ids                                    # history may see an expired one
    assert later not in past.ids                              # but never one not in force yet


def test_lessons_check_when_they_apply(services, settings):
    conn = services.db.conn
    only = L.add(conn, "Quote prices in euros", "chat")
    conn.execute("UPDATE lessons SET applies_when='pricing questions' WHERE id=?", (only["id"],))
    nope = L.add(conn, "Always add a summary table", "chat")
    conn.execute("UPDATE lessons SET exceptions='one line answers' WHERE id=?", (nope["id"],))
    skipped = []
    got = {x["id"] for x in L.for_task(conn, settings, "chat", task="give me a one line answer about the roadmap", skipped=skipped)}
    assert got == set() and {s["reason"] for s in skipped} == {"exception", "not_applicable"}
    got = {x["id"] for x in L.for_task(conn, settings, "chat", task="what are our pricing questions for the euro launch")}
    assert got == {only["id"], nope["id"]}
    assert {x["id"] for x in L.for_task(conn, settings, "chat")} == {only["id"], nope["id"]}   # no task text: all apply


async def test_the_answer_trace_says_what_was_left_out_and_missing(services):
    from kbos.knowledge.answer import answer_stream
    import json
    m = services.memory
    old = m.remember("The office is in Leeds", kind="fact").memory_id
    m.correct(old, "The office is in York")
    services.knowledge.ingest_text("Office", "# Office\n\nThe office is in York, near the station.")
    done = [ev async for ev in answer_stream(services, "where is the office, and parking?", use_web=False)
            if ev["type"] == "done"][0]
    trace = json.loads(services.db.conn.execute("SELECT trace FROM messages WHERE id=?", (done["answer_id"],)).fetchone()[0])
    assert {"id": old, "reason": "superseded"} in trace["excluded"]
    assert "parking" in trace["missing"] and "office" not in trace["missing"]
