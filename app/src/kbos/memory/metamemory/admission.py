"""Admission policy: is this worth remembering, and as what? Deterministic, so it is testable and explainable.

Returns a Candidate (kind, content, subject) or None (reject). The service then decides
accept / propose / duplicate / conflict against what is already stored.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from ...knowledge.search import key_terms
from ...logging_setup import looks_secret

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
# A request to the assistant is not a memory, even without a "?": imported chat prompts ("i want create me a 12 month
# plan…", "im on console, what are the best bindings") were landing as preferences and riding along with every answer.
REQUEST = re.compile(r"^\W*(?:(?:so|ok(?:ay)?|hey|and|but|also|now|then)\b[\s,]*)*(?:what|whats|what's|how|why|where|which|who|"
                     r"is there|are there|can (?:i|you|we)|could (?:i|you|we)|should i|do you|does (?:it|this))\b|"
                     r"\b(?:can|could|would|will) you\b|\bhow (?:do|can|should|would|to)\b|\bwhat (?:is|are|should|would|can|some)\b|"
                     r"\b(?:help|make|create|give|show|tell|write|build|find|get|send|teach) me\b|"
                     r"\bi (?:want|would like|'d like) (?:to|you|a|an|this|that|these|those|it|something|some|more|help|"
                     r"create|make|build|the|my)\b|\bi need (?:you|help|a|an|some|something)\b", re.I)   # "i need to … by Friday" is a thread
# Not a stated preference: a reaction to the last reply ("I hate it", "I really like this plan"), pasted rules or code
# (bullets, arrows, "You MUST…", backticks, URLs), or a long paste. They stay in the conversation / knowledge, not memory.
REACTION = re.compile(r"\bi (?:really )?(?:like|love|hate|dislike) (?:it|this|that|them|these|those|him|her)\b", re.I)
PASTED = re.compile(r"^\s*(?:[-*•→>⚠]|\d+[.)\t])|\byou (?:must|should|never|always)\b|\bthis tool\b|[`<>{}]|https?://|^\s*important:",
                    re.I)
PREFERENCE_MAX_WORDS = 40


def is_request(text: str) -> bool:
    return text.rstrip().endswith("?") or bool(REQUEST.search(text))


def not_a_preference(text: str) -> bool:
    return (is_request(text) or bool(REACTION.search(text)) or bool(PASTED.search(text))
            or len(text.split()) > PREFERENCE_MAX_WORDS)


PRONOUNS = {"i", "me", "my", "we", "us", "you", "it", "really", "always", "never", "please", "like", "prefer", "want",
            "love", "hate", "dislike", "don't", "do", "not", "use", "give", "write"}


# Trust = who wrote it. You (and your own chat words) = high; KBOS itself, Claude via MCP, run lessons = medium;
# AI workers, imported documents, tools = low. Low-trust memories never approve a claim on their own (claims.py).
TRUST_BY_SOURCE = {"user": "high", "message": "high", "correction": "high", "handoff": "high",
                   "lesson": "medium", "claude": "medium", "mcp": "medium", "kbos": "medium",
                   "perplexity": "medium",   # what another assistant learned about you: medium — you didn't write it yourself
                   "board": "low"}           # a finished board card: an AI worker's result from evidence — evidence never vouches
TRUST_RANK = {"low": 0, "medium": 1, "high": 2}
SCOPE = re.compile(r"global|(project|client):[\w .\-]{1,60}")   # who a memory is for: everyone, or one project / client
TEMP = re.compile(r"^\s*(?:temp|tmp)\s*:|\b(?:just for now|for now only|temporarily|ignore after today)\b", re.I)


def trust_for(source_type: str) -> str:
    return TRUST_BY_SOURCE.get(source_type, "low")


def gate(text: str, kind: str, trust: str) -> str | None:
    """Why a write is refused, or None to let it through (secrets are refused earlier, in classify)."""
    from ...knowledge.evidence import INJECTION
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


ENGLISH = {"the", "i", "my", "me", "is", "and", "to", "a", "of", "we", "you", "it", "in", "for", "that", "this", "with",
           "have", "be", "are", "not", "prefer", "like", "want", "will", "our", "on", "at", "do", "don't", "am", "i'm"}


def non_english(text: str) -> bool:
    """Probably not English (so the English rules can't read it): mostly non-Latin letters, or no common English word."""
    letters = [c for c in text if c.isalpha()]
    if len(letters) < 10:
        return False
    if sum(c.isascii() for c in letters) / len(letters) < 0.6:
        return True
    words = re.findall(r"[a-z']+", text.lower())
    return len(words) >= 4 and not any(w in ENGLISH for w in words)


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
    if is_request(text) or len(text.split()) < 4:
        return None  # questions, requests and chatter are not memories
    kind = _kind(text)
    if kind is None:
        return None
    return Candidate(kind, text, subject_of(kind, text))


def _kind(text: str) -> str | None:
    if DECISION.search(text):
        return "decision"
    if FACT.search(text):
        return "fact"
    if PREFERENCE.search(text) and not not_a_preference(text):
        return "preference"
    if COMMITMENT.search(text) and TIME_HINT.search(text):
        return "thread"  # an open commitment shows up in Today until closed
    return None


def similar(a: str, b: str) -> float:
    ta, tb = set(key_terms(a)), set(key_terms(b))
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)
