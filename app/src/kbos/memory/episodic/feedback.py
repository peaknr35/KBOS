"""Feedback on an answer (👍 / 👎 / a correction): the loop's evaluate → record → reconsolidate for chat (M29).

One call does, in order: check the answer exists and has no feedback yet → learn from the outcome (links and
helped/hurt on the memories the answer used) → record an episode (your words verbatim) → for a bad answer, work out
which layer failed and feed that into lesson proposals → save a correction as an explicit fact from you (source
`correction`, high trust; it supersedes an active memory about the same subject). No model call anywhere."""

from __future__ import annotations

import json

from ...storage import tx
from . import episodes

VERDICTS = ("good", "bad")
USED_TOP = 3        # memories credited / blamed per answer: the top matches only


class FeedbackError(ValueError):
    pass


def _answer(conn, answer_id: str) -> dict:
    r = conn.execute("SELECT id, conversation_id, content, citations, trace FROM messages WHERE id=? AND role='assistant'",
                     (answer_id,)).fetchone()
    if not r:
        raise FeedbackError(f"no answer {answer_id}")
    trace = json.loads(r["trace"] or "{}")
    if not trace.get("question"):
        q = conn.execute("SELECT content FROM messages WHERE conversation_id=? AND role='user' AND created_at <= "
                         "(SELECT created_at FROM messages WHERE id=?) ORDER BY created_at DESC LIMIT 1",
                         (r["conversation_id"], answer_id)).fetchone()
        trace["question"] = q[0] if q else ""
    return {"id": r["id"], "answer": r["content"], "trace": trace}


def give(svc, answer_id: str, verdict: str, correction: str | None = None,
         source: tuple[str, str] | None = None) -> dict:
    """Returns {episode, learned, attribution, fix, lessons_proposed, memory}.
    source: who the correction is from. Default = you (the CLI, voice, the dashboard): high trust, replaces the old
    fact. An AI tool over MCP or a REST script passes its own source, so its correction waits for your yes."""
    if verdict not in VERDICTS:
        raise FeedbackError("feedback is good or bad")
    correction = (correction or "").strip() or None
    if correction and verdict == "good":
        verdict = "bad"                                   # a correction means it wasn't right
    conn = svc.db.conn
    a = _answer(conn, answer_id)
    if episodes.for_ref(conn, answer_id):
        raise FeedbackError("this answer already has feedback")
    trace, good = a["trace"], verdict == "good"
    if good:                                             # 👍: the call on whether to search your notes was right too (M52)
        from ...lab.judgments import mark
        mark(conn, ref=answer_id, right=True)
    layer, detail = (None, {})
    if not good:                   # attribute first, on memory as it was when the answer was given (learning marks it next)
        from ..metamemory.attribution import attribute
        layer, detail = attribute(svc, trace, correction)
    # credit or blame only the strongest matches (relevance order): a long question also matches memories the answer
    # never leaned on, and wiring all of them together would be the co-retrieval learning this loop avoids
    used = (trace.get("matched_ids") or [])[:USED_TOP]
    learned = svc.memory.learn_from_outcome(used, good, reason=(correction or "marked wrong"))
    actions = {k: trace.get(k) for k in ("memory_ids", "matched_ids", "evidence_ids", "cited_ids", "lesson_ids", "provider", "model")}
    observed = {"cited": len(trace.get("cited_ids") or []), "memory_abstained": trace.get("memory_abstained"),
                "answer": (a["answer"] or "")[:600], "attribution_detail": detail}
    with tx(conn):
        ep = episodes.record(conn, "answer", trace.get("question") or "(question not kept)", verdict, ref=answer_id,
                             actions=actions, observed=observed, feedback=correction)
        if layer:
            episodes.set_attribution(conn, ep["id"], layer)
    from ..procedural import lessons
    retire = lessons.score_use(conn, trace.get("lesson_ids") or [], ep["id"], good)   # the lessons this answer followed
    proposed = []
    if layer in ("retrieved_not_used", "reasoning"):       # what a standing rule can fix; repeats only (note_issues)
        proposed = lessons.note_issues(conn, svc.settings, "role:chat",
                                       [{"type": f"answer_{layer}", "detail": correction or trace.get("question", "")}],
                                       answer_id, source="feedback", episode_id=ep["id"])
    if correction:                 # M54: a corrected answer goes into the mistake log with your correction as the fix
        from ..procedural import failures
        failures.safe_record(conn, trace.get("question") or "(question not kept)", (a["answer"] or "")[:600], correction,
                             agent="role:chat", category="wrong-fact" if layer != "reasoning" else "other", severity=2,
                             fix=correction, ref=f"answer:{answer_id}", model=trace.get("model") or "")
    saved = []
    if correction:                 # you stating what's true: an explicit fact from you (high trust, supersedes its subject)
        saved = [svc.memory.remember(correction, kind="fact", source=source or ("correction", answer_id)).as_dict()]
    from ..metamemory.attribution import FIX
    return {"episode": episodes.get(conn, ep["id"]), "learned": learned, "attribution": layer,
            "fix": FIX.get(layer, ""), "lessons_proposed": [p["id"] for p in proposed], "lessons_up_for_retirement": retire,
            "memory": saved}
