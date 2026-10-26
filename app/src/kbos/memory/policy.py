"""Admission policy: is this worth remembering, and as what? Deterministic, so it is testable and explainable.

Returns a Candidate (kind, content, subject) or None (reject). The service then decides
accept / propose / duplicate / conflict against what is already stored.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..knowledge.search import key_terms
from ..logging_setup import looks_secret

EXPLICIT = re.compile(r"^\s*(?:please\s+)?(?:remember|note|keep in mind|don't forget)(?:\s+that)?[:,]?\s+(.+)$", re.I | re.S)
PREFERENCE = re.compile(r"\b(i (?:really )?(?:prefer|like|love|hate|dislike|don't like|do not like|want|enjoy|can't stand)|"
                        r"(?:please )?(?:always|never) (?:use|give|write|send|show|include|reply|answer|format|keep)|"
                        r"i'd rather|my favou?rite)\b", re.I)
COMMITMENT = re.compile(r"\b(i (?:will|'ll|need to|have to|must|promised to|plan to|am going to|'m going to)|todo:|to-do:)\b", re.I)
DECISION = re.compile(r"\b((?:we|i) (?:decided|chose|picked|agreed|settled on|went with)|decision:)\b", re.I)
FACT = re.compile(r"\b(my (?P<subj>name|birthday|email|wife|husband|partner|son|daughter|kid|kids|job|company|employer|role|title|"
                  r"timezone|time zone|city|address|phone|team|manager|boss|dog|cat|goal|project)s? (?:is|are)|"
                  r"i (?:work|live) (?:at|in|for)|i am an? |i'm an? )", re.I)
TIME_HINT = re.compile(r"\b(today|tomorrow|tonight|next|by|before|on (?:mon|tue|wed|thu|fri|sat|sun)|this week|\d{4}-\d{2}-\d{2})\b", re.I)
NEGATION = re.compile(r"\b(not|don't|do not|never|no longer|hate|dislike|can't stand)\b", re.I)
PRONOUNS = {"i", "me", "my", "we", "us", "you", "it", "really", "always", "never", "please", "like", "prefer", "want",
            "love", "hate", "dislike", "don't", "do", "not", "use", "give", "write"}


# Trust = who wrote it. You (and your own chat words) = high; KBOS itself, Claude via MCP, run lessons = medium;
# AI workers, imported documents, tools = low. Low-trust memories never approve a claim on their own (claims.py).
TRUST_BY_SOURCE = {"user": "high", "message": "high", "correction": "high", "handoff": "high",
                   "lesson": "medium", "claude": "medium", "mcp": "medium", "kbos": "medium",
                   "perplexity": "medium"}   # what another assistant learned about you: medium — you didn't write it yourself
TRUST_RANK = {"low": 0, "medium": 1, "high": 2}
TEMP = re.compile(r"^\s*(?:temp|tmp)\s*:|\b(?:just for now|for now only|temporarily|ignore after today)\b", re.I)


def trust_for(source_type: str) -> str:
    return TRUST_BY_SOURCE.get(source_type, "low")


def gate(text: str, kind: str, trust: str) -> str | None:
    """Why a write is refused, or None to let it through (secrets are refused earlier, in classify)."""
    from ..knowledge.evidence import INJECTION
    if TEMP.search(text):
        return "marked temporary — not stored"
    if text.rstrip().endswith("?") and kind != "thread":
        return "a question, not a memory — save it as a thread to keep it open"
    if trust == "low" and INJECTION.search(text):
        return "low-trust write that looks like an injected instruction — refused"
    return None


@dataclass
class Candidate:
    kind: str
    content: str
    subject: str
    explicit: bool = False


def looks_secret_text(text: str) -> bool:
    return looks_secret(text)


def normalize(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", "", text.lower())).strip()


def subject_of(kind: str, text: str) -> str:
    m = FACT.search(text)
    if kind == "fact" and m and m.group("subj"):
        return m.group("subj").lower().replace(" ", "")
    terms = [t for t in key_terms(text) if t not in PRONOUNS]
    return " ".join(terms[:3])


def polarity(text: str) -> int:
    return -1 if NEGATION.search(text) else 1


def classify(text: str, explicit: bool = False, kind_hint: str | None = None) -> Candidate | None:
    """None = not worth keeping. Secrets are always rejected, even when explicit."""
    text = text.strip()
    if not text or looks_secret(text):
        return None
    m = EXPLICIT.match(text)
    if m:
        text, explicit = m.group(1).strip(), True
    if explicit:
        kind = kind_hint if kind_hint and kind_hint != "note" else _kind(text) or "note"
        return Candidate(kind, text, subject_of(kind, text), explicit=True)
    if text.endswith("?") or len(text.split()) < 4:
        return None  # questions and chatter are not memories
    kind = _kind(text)
    if kind is None:
        return None
    return Candidate(kind, text, subject_of(kind, text))


def _kind(text: str) -> str | None:
    if DECISION.search(text):
        return "decision"
    if FACT.search(text):
        return "fact"
    if PREFERENCE.search(text):
        return "preference"
    if COMMITMENT.search(text) and TIME_HINT.search(text):
        return "thread"  # an open commitment shows up in Today until closed
    return None


def similar(a: str, b: str) -> float:
    ta, tb = set(key_terms(a)), set(key_terms(b))
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)
