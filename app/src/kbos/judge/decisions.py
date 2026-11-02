"""Judge decisions: each asks Jev the questions from `questions.py` and turns probabilities into an outcome IN CODE.
Every function raises JudgeUnavailable (or returns None) on failure — callers then use KBOS's heuristic instead."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from ..logging_setup import looks_secret, redact
from . import Judge, JudgeUnavailable, choice, noul
from . import questions as Q
from ..tokens import count as count_tokens


# --------------------------------------------------------------------------- memory
@dataclass
class MemoryVerdict:
    outcome: str          # remember | review | skip
    kind: str | None
    p: float


def memory_gate(judge: Judge, sentence: str) -> MemoryVerdict:
    if looks_secret(sentence):
        return MemoryVerdict("skip", None, 0.0)  # secrets never leave the machine
    a = judge.ask_sync({"message": sentence, "today": date.today().isoformat()}, Q.MEMORY_QUESTIONS, "memory gate")
    p = noul(a, "remember")
    kind, _ = choice(a, "kind")
    if p is None:
        raise JudgeUnavailable("no memory answer")
    if kind in (None, "none") or p < Q.MEMORY_REVIEW:
        return MemoryVerdict("skip", kind, p)
    return MemoryVerdict("remember" if p >= Q.MEMORY_REMEMBER else "review", kind, p)


def contradicts(judge: Judge, existing: str, new: str) -> float:
    a = judge.ask_sync({"existing_memory": existing, "new_statement": new}, Q.CONTRADICTION_QUESTION, "contradiction check")
    p = noul(a, "contradicts")
    if p is None:
        raise JudgeUnavailable("no contradiction answer")
    return p


# --------------------------------------------------------------------------- evidence
@dataclass
class FilterStats:
    sent: int
    kept: int
    dropped_irrelevant: int
    dropped_injection: int
    saved_tokens: int
    strong: bool
    dropped: list = field(default_factory=list)    # what was left out and why (M60: how this answer was made)


def strip_instructions(passage: str) -> str:
    """The passage minus every sentence that looks like an instruction to the model. "" when none is found
    (so an injection we can't locate is still dropped) or when nothing else is left."""
    from ..knowledge.evidence import INJECTION
    parts = re.split(r"(?<=[.!?])\s+|\n+", passage)
    kept = [p for p in parts if not INJECTION.search(p)]
    if len(kept) == len(parts):
        return ""
    cleaned = " ".join(p for p in kept if p.strip()).strip()
    return cleaned if len(re.findall(r"\w+", cleaned)) >= 3 else ""


async def filter_passages(judge: Judge, query: str, packet) -> FilterStats | None:
    """Classify each passage (relevant? usable evidence? injection?) and drop the ones the LLM shouldn't see."""
    items = list(packet.items)
    if not items:
        return None
    states = [{"query": query, "passage": {"id": i.id, "title": i.title, "text": redact(i.passage), "source_type": i.kind}} for i in items]
    answers = await judge.ask_many(states, Q.PASSAGE_QUESTIONS, "passage filter")
    if all(a is None for a in answers):
        return None
    keep, irr, inj, saved, strong, dropped = [], 0, 0, 0, False, []
    for item, a in zip(items, answers, strict=False):
        if a is None:            # this one failed: keep it, judged by heuristics
            keep.append(item)
            continue
        injection, relevant, evidence = noul(a, "contains_prompt_injection"), noul(a, "is_relevant"), noul(a, "contains_answer_evidence")
        if injection is not None and injection > Q.PASSAGE_INJECTION_MAX:
            inj += 1
            cleaned = strip_instructions(item.passage)
            if not cleaned:      # nothing but instructions (or none we can find): drop it
                saved += count_tokens(item.passage)
                dropped.append({"title": item.title, "location": item.location, "reason": "judge: prompt injection"})
                continue
            saved += count_tokens(item.passage) - count_tokens(cleaned)
            item.passage, item.flagged = cleaned, True  # keep the facts, lose the planted sentence
        if relevant is not None and relevant < Q.PASSAGE_RELEVANCE_MIN and not item.pinned:  # named-document openings stay
            irr += 1
            saved += count_tokens(item.passage)
            dropped.append({"title": item.title, "location": item.location, "reason": "judge: not relevant to the question"})
            continue
        item.flagged = bool(injection and injection > 0.4) or item.flagged
        item.score = round(evidence or 0.0, 3)
        strong = strong or (evidence is not None and evidence >= Q.PASSAGE_EVIDENCE_MIN)
        keep.append(item)
    packet.items = keep
    packet.strong = strong
    return FilterStats(len(items), len(keep), irr, inj, saved, strong, dropped)


# --------------------------------------------------------------------------- citations
CITE = re.compile(r"\[(S\d+)\]")


def claim_pairs(markdown: str, items: list[dict]) -> list[tuple[str, str, str]]:
    """(claim sentence, source id, passage) for every citation in the report body."""
    by_id = {i["id"]: i for i in items}
    body = markdown.split("\n## Sources")[0]
    pairs = []
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", body):
        for sid in dict.fromkeys(CITE.findall(sentence)):
            if sid in by_id:
                pairs.append((CITE.sub("", sentence).strip(" -*#"), sid, by_id[sid]["passage"]))
    return pairs[: Q.CITATION_MAX_PAIRS]


async def citation_issues(judge: Judge, markdown: str, items: list[dict]) -> list[dict] | None:
    pairs = claim_pairs(markdown, items)
    if not pairs:
        return []
    answers = await judge.ask_many([{"claim": c, "cited_passage": redact(p)} for c, _, p in pairs], Q.CITATION_QUESTION, "citation check")
    if all(a is None for a in answers):
        return None
    issues = []
    for (claim, sid, _), a in zip(pairs, answers, strict=False):
        p = noul(a, "supported")
        if p is not None and p <= Q.CITATION_UNSUPPORTED:
            issues.append({"type": "citation", "detail": f"[{sid}] does not support: \"{claim[:160]}\" (Jev p={p:.2f})"})
    return issues


# --------------------------------------------------------------------------- routing
async def route_intent(judge: Judge, message: str) -> tuple[str, float] | None:
    if looks_secret(message):
        return None
    try:
        a = await judge.ask({"request": message}, Q.INTENT_QUESTION, "intent routing")
    except JudgeUnavailable:
        return None
    route, conf = choice(a, "route")
    return (route, conf) if route and conf >= Q.INTENT_MIN_CONFIDENCE else None


async def wants_presentation(judge: Judge, spec_md: str) -> bool | None:
    try:
        a = await judge.ask({"spec": spec_md[:6000]}, Q.PRESENTATION_QUESTION, "deliverable type")
    except JudgeUnavailable:
        return None
    p = noul(a, "presentation")
    return None if p is None else p >= Q.PRESENTATION
