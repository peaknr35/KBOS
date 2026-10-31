"""The cognitive loop (M29): append-only episodes, feedback that learns from the outcome (not co-retrieval), recall that
abstains, lessons that need evidence and a test, and failure attribution by layer."""

from __future__ import annotations

import sqlite3

import pytest

from kbos.memory.episodic import episodes
from kbos.memory.episodic.feedback import FeedbackError, give
from kbos.memory.metamemory.attribution import attribute
from kbos.memory.procedural import lessons as L


def _answer(services, question: str, memory_ids=(), matched=(), cited=(), titles=None) -> str:
    """Store an answer the way knowledge/answer.py does, with its trace."""
    from kbos.knowledge.answer import _archive
    trace = {"question": question, "memory_ids": list(memory_ids), "matched_ids": list(matched),
             "evidence_ids": list((titles or {}).keys()), "cited_ids": list(cited), "evidence_titles": titles or {}}
    _, _, answer_id = _archive(services, None, question, "an answer", [{"id": c} for c in cited],
                               {"provider": "stub", "model": "stub-1", "tokens_in": 1, "tokens_out": 1}, "web", trace)
    return answer_id


# ---------------- episodes ----------------

def test_episodes_are_append_only_and_attribution_is_set_once(services):
    conn = services.db.conn
    ep = episodes.record(conn, "answer", "when do we meet?", "bad", feedback="  Tuesdays, not Mondays  ",
                         inference="probably the old calendar")
    assert ep["feedback"] == "  Tuesdays, not Mondays  "                       # verbatim, never edited
    with pytest.raises(sqlite3.IntegrityError, match="append-only"):
        conn.execute("UPDATE episodes SET feedback='changed' WHERE id=?", (ep["id"],))
    episodes.set_attribution(conn, ep["id"], "stale")
    episodes.set_attribution(conn, ep["id"], "reasoning")                       # ignored: set once
    assert episodes.get(conn, ep["id"])["attribution"] == "stale"
    with pytest.raises(episodes.EpisodeError):
        episodes.record(conn, "answer", "x", "maybe")


def test_purging_a_memory_removes_it_from_episodes(services):
    m = services.memory
    mid = m.remember("The vendor is Granite Co", kind="fact").memory_id
    ep = episodes.record(services.db.conn, "answer", "who is the vendor?", "good", actions={"matched_ids": [mid, "other"]})
    assert m.forget(mid, purge=True)["episodes"] == 1
    assert episodes.get(services.db.conn, ep["id"])["actions"]["matched_ids"] == ["other"]


def test_for_task_brings_back_what_went_wrong_first(services):
    conn = services.db.conn
    episodes.record(conn, "run", "weekly seo report for plumbers", "passed")
    bad = episodes.record(conn, "run", "weekly seo report for roofers", "failed")
    episodes.record(conn, "run", "bake a cake", "failed")
    got = episodes.for_task(conn, "seo report for electricians weekly")
    assert got[0]["id"] == bad["id"] and len(got) == 2


# ---------------- feedback: learn from the outcome ----------------

def test_good_feedback_grows_links_bad_shrinks_and_marks(services):
    m = services.memory
    a = m.remember("The steering group meets on the first Monday", kind="fact").memory_id
    b = m.remember("The steering group charter lives in the shared drive", kind="fact").memory_id
    good = give(services, _answer(services, "steering group?", [a, b], [a, b]), "good")
    assert good["episode"]["outcome"] == "good" and good["attribution"] is None
    w = services.db.conn.execute("SELECT weight FROM associations").fetchone()[0]
    bad = give(services, _answer(services, "steering group?", [a, b], [a, b]), "bad")
    assert services.db.conn.execute("SELECT weight FROM associations").fetchone()[0] < w
    row = services.db.conn.execute("SELECT helped, hurt, stale_reason FROM memories WHERE id=?", (a,)).fetchone()
    assert (row["helped"], row["hurt"]) == (1, 1) and row["stale_reason"]
    assert bad["episode"]["attribution"]


def test_attribution_sees_memory_as_it_was_not_after_learning(services):
    """A wrong answer that used an ordinary memory, when the right figure exists nowhere: not_known — never 'stale'
    just because this very feedback marked the memory as hurt first."""
    m = services.memory
    old = m.remember("Emergency callouts cost 150 dollars on weekends", kind="fact").memory_id
    services.knowledge.ingest_text("Pricing sheet", "# Pricing sheet\n\nEmergency callouts cost 150 dollars on weekends.")
    aid = _answer(services, "what do emergency callouts cost on weekends?", [old], [old], ["S1"], {"S1": "Pricing sheet"})
    r = give(services, aid, "bad", correction="Emergency callouts cost 180 dollars on weekends")
    assert r["attribution"] == "not_known"
    assert services.db.conn.execute("SELECT status FROM memories WHERE id=?", (old,)).fetchone()[0] == "superseded"


def test_feedback_credits_only_the_top_matches(services):
    m = services.memory
    ids = [m.remember(f"Fact number {i} about the steering group", kind="fact").memory_id for i in range(6)]
    r = give(services, _answer(services, "steering group?", ids, ids), "good")
    assert r["learned"]["memories"] == 3                                        # found live: 8 credited for one answer
    helped = [services.db.conn.execute("SELECT helped FROM memories WHERE id=?", (i,)).fetchone()[0] for i in ids]
    assert helped == [1, 1, 1, 0, 0, 0]


def test_feedback_once_per_answer_and_a_correction_is_your_words(services):
    aid = _answer(services, "what does an emergency visit cost?")
    r = give(services, aid, "good", correction="An emergency visit costs $180 flat")
    assert r["episode"]["outcome"] == "bad"                                       # a correction means it wasn't right
    assert r["episode"]["feedback"] == "An emergency visit costs $180 flat"
    assert any(d.get("action") in ("accept", "propose") for d in r["memory"])     # saved through the normal path
    with pytest.raises(FeedbackError, match="already"):
        give(services, aid, "bad")
    with pytest.raises(FeedbackError, match="no answer"):
        give(services, "msg_nope", "good")


# ---------------- recall can say "nothing reliable" ----------------

def test_recall_abstains_below_the_floor_and_keeps_pinned(services):
    m = services.memory
    pinned = m.remember("Answer in British English", kind="preference", pinned=True).memory_id
    m.remember("The garage door code is changed every quarter", kind="fact")
    p = m.recall("what quarter did the marketing budget close")
    assert p.abstained and pinned in p.ids and not p.matched_ids
    hit = m.recall("garage door code")
    assert not hit.abstained and hit.matched_ids
    # found live: a long, chatty question must still reach the memory that matches what matters
    v = m.remember("This KBOS is version 2026.10.29.4, released on 2026-10-29", kind="fact").memory_id
    chatty = m.recall("Which version of KBOS am I running right now?")
    assert v in chatty.matched_ids and not chatty.abstained


async def test_answers_store_their_trace_and_return_an_answer_id(services):
    from kbos.knowledge.answer import answer_stream
    services.knowledge.ingest_text("Pricing", "# Pricing\n\nEmergency visits cost $180 flat.")
    done = [ev async for ev in answer_stream(services, "what do emergency visits cost?", use_web=False) if ev["type"] == "done"][0]
    assert done["answer_id"]
    import json
    trace = json.loads(services.db.conn.execute("SELECT trace FROM messages WHERE id=?", (done["answer_id"],)).fetchone()[0])
    assert trace["question"].startswith("what do emergency") and "evidence_ids" in trace and "matched_ids" in trace
    assert services.db.conn.execute("SELECT COUNT(*) FROM associations").fetchone()[0] == 0   # answering taught no links


async def test_chat_follows_your_lessons_and_feedback_scores_them(services):
    from kbos.knowledge.answer import answer_stream
    les = L.add(services.db.conn, "Always give prices in euros", "chat")
    assert les["scope"] == "role:chat"
    services.knowledge.ingest_text("Pricing", "# Pricing\n\nEmergency visits cost 180 euros.")
    seen = {}
    real = services.provider

    def spy(name=None, byok=None):
        p = real(name, byok)
        orig = p.stream

        def stream(req):
            seen["system"] = req.system
            return orig(req)
        p.stream = stream
        return p
    services.provider = spy
    done = [ev async for ev in answer_stream(services, "what do emergency visits cost?", use_web=False) if ev["type"] == "done"][0]
    sysp = seen.get("system", "")    # M50: KBOS's stable rules come first (cacheable); lessons follow, and say the rules win
    assert "Always give prices in euros" in sysp and sysp.index("DATA") < sysp.index("Always give")
    assert "KBOS's own rules, which always come first" in sysp
    give(services, done["answer_id"], "bad")
    assert len(L.get(services.db.conn, les["id"])["counterevidence"]) == 1


# ---------------- lessons need evidence and a test ----------------

def test_proposed_lessons_need_evidence_a_test_and_no_counterevidence(services, settings):
    conn = services.db.conn
    bare = L.add(conn, "Always cite the pricing page", "role:writer", status="proposed", source="verifier")
    with pytest.raises(L.LessonError, match="no supporting episode"):
        L.set_status(conn, bare["id"], "active")
    ep = episodes.record(conn, "run", "pricing report", "failed")
    ok = L.add(conn, "Lead with the price", "role:writer", status="proposed", source="verifier",
               supporting_episodes=[ep["id"]], test="The next 3 pricing reports start with the price")
    assert L.set_status(conn, ok["id"], "active")["status"] == "active"
    yours = L.add(conn, "Use metric units", "all")                               # yours: trusted at once
    assert yours["status"] == "active" and L.promotion_problems(yours) == []
    contra = L.add(conn, "Skip the summary", "role:writer", status="proposed", source="verifier",
                   supporting_episodes=[ep["id"]], test="x")
    conn.execute("UPDATE lessons SET counterevidence='[\"ep_x\"]' WHERE id=?", (contra["id"],))
    with pytest.raises(L.LessonError, match="contradict"):
        L.set_status(conn, contra["id"], "active")


def test_three_bad_uses_put_a_lesson_up_for_retirement(services):
    conn = services.db.conn
    les = L.add(conn, "Write shorter intros", "role:writer")
    flagged = []
    for i in range(3):
        ep = episodes.record(conn, "run", f"post {i}", "failed")
        flagged += L.score_use(conn, [les["id"]], ep["id"], good=False)
    assert flagged == [les["id"]]
    review = {x["id"]: x for x in L.to_review(conn)}
    assert review[les["id"]]["retire_suggested"] and len(review[les["id"]]["counterevidence"]) == 3
    good = episodes.record(conn, "run", "post 4", "passed")
    L.score_use(conn, [les["id"]], good["id"], good=True)
    assert L.get(conn, les["id"])["bad_streak"] == 0


def test_proposals_from_repeats_cite_their_episodes(services, settings):
    conn = services.db.conn
    props = []
    for i in range(settings.lessons.propose_after):
        ep = episodes.record(conn, "run", f"report {i}", "failed")
        props += L.note_issues(conn, settings, "team:seo-team", [{"type": "requirement", "detail": "never ranks what to publish first"}],
                               f"run_{i}", "verifier", episode_id=ep["id"])
    assert len(props) == 1 and len(props[0]["supporting_episodes"]) == settings.lessons.propose_after and props[0]["test"]
    assert L.promotion_problems(L.get(conn, props[0]["id"])) == []


# ---------------- which layer failed ----------------

def test_attribution_layers(services):
    m, k = services.memory, services.knowledge
    k.ingest_text("Pricing sheet", "# Pricing sheet\n\nEmergency callouts cost 180 dollars on weekends.")
    base = {"question": "what do emergency callouts cost?", "memory_ids": [], "matched_ids": []}
    assert attribute(services, {**base}, "Glacier tours leave from Reykjavik harbour")[0] == "not_known"
    assert attribute(services, {**base, "evidence_titles": {}}, "weekends 180 dollars")[0] == "not_retrieved"
    seen = {**base, "evidence_titles": {"S1": "Pricing sheet"}, "cited_ids": []}
    assert attribute(services, seen, "weekends 180 dollars")[0] == "retrieved_not_used"
    assert attribute(services, {**seen, "cited_ids": ["S1"]}, "weekends 180 dollars")[0] == "reasoning"
    old = m.remember("Callouts cost 150 dollars", kind="fact").memory_id
    m.correct(old, "Callouts cost 180 dollars")
    assert attribute(services, {**base, "matched_ids": [old]}, "180")[0] == "stale"
