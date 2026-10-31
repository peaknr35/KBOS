"""Failure attribution: when an answer was wrong, which layer failed? (M29, from llm-factory's eval/diagnose.)

Worked out by code from what can be seen, no model call, so the right fix gets made instead of a guess:
  not_known           nothing in your notes or memory matches the correction: import it, or tell KBOS
  not_retrieved       it exists, but wasn't among the evidence the answer saw: a retrieval problem
  retrieved_not_used  it was in the evidence, but the answer didn't cite it: a lesson about using evidence
  stale               a memory the answer relied on was superseded, in conflict, or already marked hurt
  reasoning           the right evidence was there and cited, and the answer still went wrong: a lesson
Persistent `reasoning` failures that lessons don't fix are what can justify the adapter lab (lab/, M30)."""

from __future__ import annotations

from ...knowledge.search import key_terms

LAYERS = ("not_known", "not_retrieved", "retrieved_not_used", "stale", "reasoning")
FIX = {
    "not_known": "Add it: import the document or tell KBOS (`kbos remember`).",
    "not_retrieved": "Retrieval missed it: shown in the weekly review so the search can be tuned.",
    "retrieved_not_used": "The answer ignored good evidence: a lesson about using it is proposed after repeats.",
    "stale": "A memory it relied on is out of date: review it on the Memory screen.",
    "reasoning": "The evidence was right and the answer still went wrong: a lesson is proposed after repeats.",
}


def _norm(s: str) -> str:
    return " ".join(str(s or "").lower().split())


def attribute(svc, trace: dict, correction: str | None) -> tuple[str, dict]:
    """(layer, details). `trace` is what the answer relied on (knowledge/answer.py); `correction` is your words."""
    conn = svc.db.conn
    question = str(trace.get("question") or "")
    used = [i for i in trace.get("matched_ids") or [] if i]
    if used:
        bad = conn.execute(f"SELECT id, status, stale_reason, hurt, helped FROM memories WHERE id IN ({','.join('?' * len(used))})",
                           used).fetchall()
        stale = [r["id"] for r in bad if r["status"] in ("superseded", "conflict", "forgotten")
                 or (r["stale_reason"] and r["hurt"] > r["helped"])]
        if stale:
            return "stale", {"memories": stale}
    # what the right answer is about: the correction's own terms (what you added), else the question's
    q_terms = set(key_terms(question))
    terms = [t for t in key_terms(correction or "") if t not in q_terms] or list(q_terms)
    if not terms:
        return "reasoning", {"why": "nothing to look up"}
    probe = " ".join(terms[:8])
    # "has the right answer" = holds the correction's distinguishing terms: all of them when there are few (a number
    # like "180" must really be there), at least half otherwise
    need = len(terms) if len(terms) <= 3 else max(1, len(terms) // 2)
    hits = [h for h in svc.knowledge.search(probe, limit=5)
            if sum(t in (h.title + " " + h.text).lower() for t in terms) >= need]
    mems = [m for m in svc.memory.search(probe, limit=5)
            if sum(t in m["content"].lower() for t in terms) >= need]
    if not hits and not mems:
        return "not_known", {"terms": terms}
    titles = {_norm(t): sid for sid, t in (trace.get("evidence_titles") or {}).items()}
    cited = set(trace.get("cited_ids") or [])
    seen = [titles[_norm(h.title)] for h in hits if _norm(h.title) in titles]
    if hits and not seen and not mems:
        return "not_retrieved", {"found": [h.title for h in hits[:3]], "terms": terms}
    if seen and not cited & set(seen):
        return "retrieved_not_used", {"evidence": seen}
    if mems and not set(m["id"] for m in mems) & set(trace.get("memory_ids") or []) and not seen:
        return "not_retrieved", {"memories": [m["id"] for m in mems[:3]], "terms": terms}
    return "reasoning", {"evidence": seen, "cited": sorted(cited)}
