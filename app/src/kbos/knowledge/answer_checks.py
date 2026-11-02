"""Deterministic checks on a finished chat answer against its evidence: no model call, a few milliseconds.

They don't change the answer; they are recorded in the trace and the `done` event so `kbos ask --why`, the dashboard and
evals can see where an answer went past its sources:
- citation ids the answer uses that aren't in the evidence ([S9] when only S1-S6 were given);
- paragraphs that state something specific (a number or a name) with no citation;
- quoted spans that appear in no passage word for word;
- numbers that no passage (and not the question) states.
"""

from __future__ import annotations

import re

CITE = re.compile(r"\[(S\d+)\]")
QUOTE = re.compile(r"[\"“]([^\"”\n]{12,300})[\"”]")
NUMBER = re.compile(r"(?<![\w.])(\d[\d,]*(?:\.\d+)?%?)")
SPECIFIC = re.compile(r"\d|\b[A-Z][a-z]{2,}\b")


def _norm(text: str) -> str:
    return " ".join(re.sub(r"[“”\"'‘’]", "", text).lower().split())


def _num(token: str) -> str:
    return token.replace(",", "").rstrip("%").rstrip(".")


def check(answer: str, items, question: str = "") -> dict:
    """{"unknown_citations", "uncited_paragraphs", "unverified_quotes", "unsupported_numbers"}; empty lists when clean."""
    ids = {i.id for i in items}
    sources = " \n ".join(f"{i.title} {i.heading} {i.passage}" for i in items)
    flat = _norm(sources)
    plain = CITE.sub(" ", answer)
    unknown = sorted(set(CITE.findall(answer)) - ids, key=lambda s: int(s[1:]))
    uncited = 0
    for para in re.split(r"\n\s*\n", answer):
        body = para.strip()
        if len(body) >= 60 and not body.startswith(("#", ">", "```")) and SPECIFIC.search(CITE.sub("", body)) \
                and not CITE.search(body):
            uncited += 1
    quotes = [q.strip() for q in QUOTE.findall(plain) if _norm(q) not in flat]
    known = {_num(n) for n in NUMBER.findall(sources + " " + question)}
    numbers = []
    for n in NUMBER.findall(plain):
        v = _num(n)
        if len(v.replace(".", "")) >= 2 and v not in known and v not in numbers:
            numbers.append(v)
    return {"unknown_citations": unknown, "uncited_paragraphs": uncited if items else 0,
            "unverified_quotes": quotes[:10], "unsupported_numbers": numbers[:20] if items else []}
