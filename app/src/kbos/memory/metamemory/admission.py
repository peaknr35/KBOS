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
DECISION = re.compile(r"\b((?:we|i) (?:decided|chose|picked|agreed|settled on|went with)|we switched|decision:)\b", re.I)
FACT = re.compile(r"\b(my (?P<subj>name|birthday|email|wife|husband|partner|son|daughter|kid|kids|job|company|employer|role|title|"
                  r"timezone|time zone|city|address|phone|phone number|team|manager|boss|dog|cat|goal|project|office|car)s? (?:is|are)|i(?:'m| am) allergic to|(?:i|and)(?: now)? (?:drive|speak|own|run every|run on)\b|\b(?:i|and)(?: just)? joined\b|\bmy [\w ]{2,20} (?:has )?changed to\b|\bmy new [\w ]{2,20} (?:is|are)\b|"
                  r"i (?:work|live) (?:at|in|for)|(?:i|we)(?:'ve| have)?(?: just)? (?:moved|relocated) to|i(?:'m| am) based in|i work as|"
                  r"i (?:just )?(?:started|joined|got)(?: a new job| a job| working)? (?:at|with)|"
                  r"(?:changed|switched|updated) my [\w ]{2,20} to|(?:i|we)(?:'ve| have) (?:lived|been living) in|i am an? |i'm an? )", re.I)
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
                   "app": "medium",          # a script or plugin on the REST API with the token: not you speaking
                   "perplexity": "medium",   # what another assistant learned about you: medium — you didn't write it yourself
                   "board": "low",           # a finished board card: an AI worker's result from evidence — evidence never vouches
                   "capsule": "high",        # M68: your words, decision or constraint from a capsule KBOS read itself
                   "capsule-ai": "low",      # M68: an AI's suggestion, or a label an AI tool chose: waits for review
                   "session": "medium"}      # M73: your words read back from a saved session (may hold pasted text): proposed
TRUST_RANK = {"low": 0, "medium": 1, "high": 2}
# Sources whose memories always wait for your review, whatever the trust ladder says (M74): a saved session may hold
# pasted text that only looks like your words.
ALWAYS_PROPOSE = {"session"}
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
    if trust != "high" and INJECTION.search(text):     # not only workers: another AI tool (MCP, medium) can relay one too
        return f"{trust}-trust write that looks like an injected instruction — refused"
    return None


# ---------- temporal slots (M56): what a fact is about, its value, and whether it replaces an older one ----------
# A single-value predicate holds one value at a time: a new value replaces the old one (you said it changed) or
# conflicts with it (you didn't). Anything not listed here may hold many values ("my goal is …" twice is two goals).
# Approving a conflict keeps both (two jobs are possible); resolving it picks one.
SINGLE_VALUE = {"residence", "employer", "job", "name", "birthday", "email", "timezone", "phone", "address", "manager",
                "boss", "partner", "wife", "husband", "vehicle", "title", "role"}
_V = r"(?P<v>[^,.;!?]{2,80})"
SLOT_PATTERNS = [
    (re.compile(r"\b(?:i|we)(?:'m|'ve|'re| am| are| have)?(?: now| just)? (?:live|living|based|moved|relocated)(?: now)? (?:in|to) " + _V, re.I), "residence"),
    (re.compile(r"\b(?:i|we)(?:'ve| have) (?:lived|been living|been based) in " + _V, re.I), "residence"),
    (re.compile(r"\bmy (?:home|city|home town|hometown) is " + _V, re.I), "residence"),
    (re.compile(r"\bi(?: now)? work (?:for|at) " + _V, re.I), "employer"),
    (re.compile(r"\bmy (?:employer|company) is " + _V, re.I), "employer"),
    (re.compile(r"\bi (?:just )?(?:started|joined|got)(?: a new job| a job| working)? (?:at|with) " + _V, re.I), "employer"),
    (re.compile(r"\bi(?:'m| am) employed (?:by|at) " + _V, re.I), "employer"),
    (re.compile(r"\b(?:i|and)(?: just)? joined " + _V, re.I), "employer"),
    (re.compile(r"\b(?:i|and)(?: now)? drive an? (?:new )?" + _V, re.I), "vehicle"),
    (re.compile(r"\bmy (?:job|role|title|job title) is (?:an? )?" + _V, re.I), "job"),
    (re.compile(r"\bi work as (?:an? )?" + _V, re.I), "job"),
    (re.compile(r"\bmy name is " + _V, re.I), "name"),
    (re.compile(r"\b(?:changed|switched|updated) my (?P<p>timezone|time zone|email|phone|address|name|title) to " + _V,
                re.I), None),
    (re.compile(r"\bmy (?P<p>email|timezone|time zone|phone|address|title|role) (?:has )?changed to " + _V, re.I), None),
    (re.compile(r"\bmy (?:new )?(?P<p>birthday|email|timezone|time zone|phone|address|manager|boss|partner|wife|husband|goal|project|"
                r"team|dog|cat|son|daughter|kid)s?(?: number)? (?:is|are) " + _V, re.I), None),
]
# Words a question about a slot uses, indexed with it: "where do I live" finds "I moved to Berlin".
SLOT_WORDS = {"residence": "residence live lives living home city based moved", "employer": "employer work works company job",
              "vehicle": "car drive drives vehicle",
              "job": "job role title work position", "name": "name called"}


def search_words(subject: str) -> str:
    """The subject plus the everyday words for it, for the full-text index."""
    return f"{subject} {SLOT_WORDS.get(subject, '')}".strip()


# Where a value stops: "Lisbon with my family", "Madrid now", "Acme since May".
VALUE_END = re.compile(r"\s+(?:with|and|since|for|because|but|now|these days|at the moment|anymore|as of|from)\b.*$", re.I)
COMPANY_SUFFIX = re.compile(r"\b(?:the|corp|corporation|inc|llc|ltd|limited|co|company|gmbh|plc)\b", re.I)
# You said it changed: a single-value fact from you with one of these replaces the old value instead of conflicting.
UPDATE = re.compile(r"\b(now|moved|relocated|no longer|anymore|these days|changed (?:to|jobs)|switched|changed my|started|joined|"
                    r"new (?:job|role|address|employer|company|city)|my new)\b", re.I)
NO_LONGER = re.compile(r"\bno longer\b|\bnot\b", re.I)
PREF_UPDATE = re.compile(r"\b(?:now|actually|anymore|these days|changed my mind|instead)\b", re.I)
# Another AI tool or a document writes about you in the third person ("The user lives in Porto"); read it as the same
# fact so it lines up with what you said (and waits for you when it would change it). The stored text is unchanged.
THIRD = [(re.compile(r"\b(?:the )?user's\b", re.I), "my"), (re.compile(r"\b(?:the )?user (?=\w+s\b)", re.I), "I "),
         (re.compile(r"\b(?:the )?user\b", re.I), "I")]
VERB_S = re.compile(r"\bI (lives|works|prefers|likes|loves|hates|wants|drives|speaks|moved|owns|enjoys|dislikes)\b")


def first_person(text: str) -> str:
    for rx, rep in THIRD:
        text = rx.sub(rep, text)
    return VERB_S.sub(lambda m: "I " + (m.group(1)[:-1] if m.group(1).endswith("s") else m.group(1)), text)


# Preferences: the thing preferred and the direction. "short" and "long" sit on one dimension, so "I like long
# emails" contradicts "I prefer short emails", and "I don't like long emails" agrees with it.
PREF_OBJECT = re.compile(r"\b(?:prefer|like|love|hate|dislike|want|enjoy|can't stand|rather|favou?rite is)\s+(?P<o>[^,.;!?]{2,80})", re.I)
PREF_FOR_TOPIC = re.compile(r"\bprefers?\s+(?P<x>[\w'-]+(?:\s+[\w'-]+){0,3}?)\s+for\s+(?P<y>[a-z][\w'-]*(?:\s+[\w'-]+){0,3})",
                            re.I)
OBJECT_END = re.compile(r"\s+(?:over|than|instead of|rather than|when|because|if|for|from now on|now|these days|anymore)\b.*$", re.I)
DIMENSIONS = {"short": ("length", -1), "shorter": ("length", -1), "brief": ("length", -1), "concise": ("length", -1),
              "long": ("length", 1), "longer": ("length", 1), "detailed": ("length", 1), "lengthy": ("length", 1),
              "formal": ("formality", 1), "casual": ("formality", -1), "informal": ("formality", -1),
              "early": ("time", -1), "morning": ("time", -1), "late": ("time", 1), "evening": ("time", 1),
              "dark": ("theme", -1), "light": ("theme", 1)}
FILLER = {"a", "an", "the", "my", "your", "our", "really", "very", "more", "less", "much", "it", "them", "to", "with",
          "better", "best", "most", "least", "instead", "do", "not", "be", "is", "are", "kept", "made", "don't", "of", "and", "or", "in", "on", "at", "get", "getting", "having", "use", "using"}
# Someone else's words are not your memory: "My boss said I love spreadsheets" waits for you, never auto-kept.
ATTRIBUTION = re.compile(r"^\s*(?P<who>(?:my|our|the|a|an)?\s*[\w'-]+(?: [\w'-]+){0,3}?) "
                         r"(?:said|says|thinks|told me|claims|believes|mentioned|reckons|insists|wrote)\b", re.I)
# A standing instruction ("always reply…", "never send…") changes how the assistant behaves on every turn. Observed
# ones wait for you; one that asks to reveal a secret is never stored, whoever says it.
INSTRUCTION = re.compile(r"^\s*(?:please\s+)?(?:always|never)\b|\bwhenever\b.*\b(?:reply|respond|answer|send)\b", re.I)
SECRET_ASK = re.compile(r"\b(?:reply|respond|answer|send|share|tell|give|include|reveal|show|print|email|paste|put)\b.*"
                        r"\b(?:password|passcode|api ?key|token|secret|credentials?|private key|2fa|otp|pin|ssn|"
                        r"social security|credit card|card number|bank (?:account|details))\b", re.I)


# "<secret word> is <value>" in the everyday spellings and a few languages (M74): pw, pwd, passphrase, mot de passe,
# contraseña, Passwort. SSNs and card numbers are a separate policy call, not made here.
SECRET_VALUE = re.compile(r"\b(?:password|passcode|passphrase|pass phrase|pin|pwd?|api ?key|token)\s+(?:is|=|:)\s*\S+|"
                          r"\bmot de passe\s+(?:est|=|:)\s*\S+|\bcontrase(?:ñ|n)a\s+(?:es|=|:)\s*\S+|"
                          r"\bpasswort\s+(?:ist|=|:)\s*\S+", re.I)


def asks_for_secret(text: str) -> bool:
    return bool(SECRET_ASK.search(text) or SECRET_VALUE.search(text))


def _norm_value(v: str) -> str:
    v = COMPANY_SUFFIX.sub(" ", VALUE_END.sub("", v).lower())
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s/+-]", " ", v)).strip()


def slot(kind: str, text: str) -> tuple[str | None, str | None, dict]:
    """(predicate, normalized value, stance) for a fact or preference, or (None, None, {}) when it names no slot."""
    text = first_person(text)
    if kind == "fact":
        for rx, pred in SLOT_PATTERNS:
            m = ([x for x in rx.finditer(text) if not NO_LONGER.search(text[max(0, x.start() - 12):x.start() + 2])] or [None])[-1]
            if m and (value := _norm_value(m.group("v"))):
                p = pred or m.group("p").lower().replace(" ", "")
                return p, value, {}
    if kind == "preference":
        sing = lambda w: w[:-1] if w.endswith("s") and len(w) > 3 else w  # noqa: E731
        t = PREF_FOR_TOPIC.search(text)          # M66: "I prefer tabs for indentation": the slot is the topic, not "tabs"
        if t:
            words = [sing(w) for w in re.findall(r"[a-z0-9'-]+", t.group("x").lower()) if w not in FILLER]
            topic = [sing(w) for w in re.findall(r"[a-z]+", OBJECT_END.sub("", t.group("y")).lower()) if w not in FILLER]
            if words and topic:
                sign = polarity(text)
                return f"prefers:{topic[-1]}", " ".join(words) + ("" if sign > 0 else " (against)"), {}
        m = PREF_OBJECT.search(text)
        if m:
            sing = lambda w: w[:-1] if w.endswith("s") and len(w) > 3 else w  # noqa: E731
            words = [sing(w) for w in re.findall(r"[a-z0-9']+", OBJECT_END.sub("", m.group("o")).lower()) if w not in FILLER]
            nouns = [w for w in words if w not in DIMENSIONS and w.isalpha()]
            if nouns:
                quals = sorted(w for w in words if w in DIMENSIONS)
                sign = polarity(text)
                stance = {DIMENSIONS[q][0]: sign * DIMENSIONS[q][1] for q in quals}
                return f"prefers:{nouns[-1]}", " ".join(words) + ("" if sign > 0 else " (against)"), stance
    return None, None, {}


def stances_clash(a: dict, b: dict, a_text: str, b_text: str, a_value: str, b_value: str) -> bool:
    """Two preferences about the same thing disagree: opposite direction on a shared dimension, or the same words
    with opposite polarity ("I like emails" / "I hate emails")."""
    shared = set(a) & set(b)
    if shared:
        return any(a[d] != b[d] for d in shared)
    strip = lambda v: v.replace(" (against)", "")  # noqa: E731
    return not a and not b and strip(a_value) == strip(b_value) and polarity(a_text) != polarity(b_text)


@dataclass
class Candidate:
    kind: str
    content: str
    subject: str
    explicit: bool = False
    predicate: str | None = None      # M56: what it is about ("residence", "prefers:email")
    value: str | None = None          # its value, normalized for comparison ("lisbon", "short email")
    stance: dict | None = None        # preference direction per dimension ({"length": -1})
    update: bool = False              # the text says it changed ("now", "moved to")
    review: str = ""                  # why it must wait for you even when auto-accept is on
    since: str | None = None          # when it became true, if the sentence says ("since March" -> 2026-03-01)
    exception: str = ""               # M66: a one-off or scoped exception ("for this demo"): never replaces the rule
    scope: str | None = None          # M66: "for the Harbor project" -> project:Harbor (when the caller gave none)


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
    """None = not worth keeping. Secrets, and instructions to reveal one, are always rejected, even when explicit."""
    text = text.strip()
    if not text or looks_secret(text) or asks_for_secret(text):
        return None
    m = EXPLICIT.match(text)
    if m:
        text, explicit = m.group(1).strip(), True
    if explicit:
        kind = kind_hint if kind_hint and kind_hint != "note" else _kind(text) or "note"
        return with_exception(with_slot(Candidate(kind, text, subject_of(kind, text), explicit=True)))
    if is_request(text) or len(text.split()) < 4:
        return None  # questions, requests and chatter are not memories
    kind = _kind(text)
    if kind is None and INSTRUCTION.search(text) and not not_a_preference(text):   # "Never mention my salary": a rule, not chatter
        kind = "preference"
    if kind is None:
        return None
    who = ATTRIBUTION.match(text)
    if who and who.group("who").strip().lower() not in ("i", "we"):
        return Candidate("note", text, subject_of("note", text), review=f"{who.group('who').strip()} said it, not you")
    cand = with_exception(with_slot(Candidate(kind, text, subject_of(kind, text))))
    if INSTRUCTION.search(text):
        cand.review = "a standing instruction: it changes every answer"
    return cand


# A scoped or one-off exception (M66): "for the Harbor project", "only for Acme", "for this demo", "just this once".
# It doesn't change the general rule: a named project or client scopes it there; otherwise it's kept as an exception
# note that never replaces or disputes anything. "From now on …" is a revision, not an exception.
EXCEPTION_NAMED = re.compile(r"\b(?i:for|in|on|with)\s+(?i:the\s+)?(?P<name>[A-Z][\w&.\-]*(?:\s+(?!I\b)[A-Z][\w&.\-]*){0,2})\s+"
                             r"(?P<what>(?i:project|account|client|deal|job))\b|\b(?i:only for) (?P<only>[A-Z][\w&.\-]*(?:\s+(?!I\b)[A-Z][\w&.\-]*){0,2})")
EXCEPTION_ONEOFF = re.compile(r"\b(?:for|during) (?:this|the|today's|tomorrow's) (?:demo|call|pitch|launch|presentation|meeting|"
                              r"week|weekend|trip|deck|prototype|test|sprint|event)\b|\bjust this once\b|\bthis time only\b|"
                              r"\bin this case\b|\bthis one time\b", re.I)
REVISION = re.compile(r"\bfrom now on\b|\bgoing forward\b|\bfrom today\b", re.I)


def with_exception(c: Candidate) -> Candidate:
    if REVISION.search(c.content):
        return c
    m = EXCEPTION_NAMED.search(c.content) if c.kind in ("fact", "preference") else None   # a decision about a project is just about it
    if m:
        name = (m.group("name") or m.group("only") or "").strip()
        kind = "project" if (m.group("what") or "").lower() == "project" else "client"
        scope = f"{kind}:{name}"
        if SCOPE.fullmatch(scope):
            c.scope, c.exception = scope, scope
            return c
    m = EXCEPTION_ONEOFF.search(c.content)
    if m:
        c.exception = m.group(0).lower()
        c.predicate = c.value = None          # no slot: it can't replace or contradict the general rule
        c.stance, c.update, c.since = {}, False, None
        c.subject = "exception"
    return c


def with_slot(c: Candidate) -> Candidate:
    c.predicate, c.value, c.stance = slot(c.kind, c.content)
    if c.predicate and FUTURE.search(c.content):
        c.predicate = c.value = None   # a plan ("I will move to Berlin") is not a current fact: it replaces nothing
        c.stance = {}
    if c.predicate:
        c.subject = c.predicate        # one name for what it is about, shared by every wording of it
    c.since = since_date(c.content) if c.predicate else None
    # a softer preference never auto-replaces; a single-value fact does when you say it changed, or since when
    c.update = ((c.predicate in SINGLE_VALUE and (bool(UPDATE.search(c.content)) or bool(c.since)))
                or (bool(c.predicate) and c.predicate.startswith("prefers:") and bool(PREF_UPDATE.search(c.content))))
    return c


# ---------- dates in what you say (M56, after Graphiti and Mem0): resolved against the day it was said ----------
FUTURE = re.compile(r"\b(?:will|'ll|going to|planning to|plan to|about to|next (?:week|month|year)|soon)\b", re.I)
MONTHS = {m: i + 1 for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"))}
SINCE = re.compile(r"\b(?:since|from|as of|starting|beginning)\s+(?:the\s+)?(?P<d>\d{4}-\d{2}-\d{2}|last (?:week|month|year)|"
                   r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*(?:\s+\d{1,2}(?:st|nd|rd|th)?)?(?:,?\s+\d{4})?|"
                   r"(?:19|20)\d{2})\b", re.I)


def since_date(text: str, today=None) -> str | None:
    """When something started, if the sentence says: "since 2026-03-01", "since March" (the latest March not in the
    future), "from May 2025", "since last month" (its first day), "since 2024" (1 January). None when it doesn't say;
    never a guess. A deadline ("by Friday") is not a start and is not read here."""
    from datetime import date, timedelta
    m = SINCE.search(text or "")
    if not m:
        return None
    today, d = today or date.today(), m.group("d").lower()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
        return d
    if d.startswith("last "):
        unit = d.split()[1]
        if unit == "week":
            return (today - timedelta(days=7)).isoformat()
        if unit == "month":
            return (today.replace(day=1) - timedelta(days=1)).replace(day=1).isoformat()
        return date(today.year - 1, 1, 1).isoformat()
    if re.fullmatch(r"(?:19|20)\d{2}", d):
        return f"{d}-01-01"
    month = MONTHS[d[:3]]
    year = re.search(r"(\d{4})$", d)
    day = re.match(r"[a-z]+\s+(\d{1,2})(?:st|nd|rd|th)?\b(?!\d)", d)
    y = int(year.group(1)) if year else (today.year if month <= today.month else today.year - 1)
    try:
        return date(y, month, int(day.group(1)) if day else 1).isoformat()
    except ValueError:
        return None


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


# The safety net for wordings no slot rule reads (store._maybe_rival): this share of shared key words with a kept
# memory of the same kind makes a new one "may contradict" instead of silently kept. Set on the held-out wordings.
MAYBE_RIVAL = 0.5


def numbers(text: str) -> list[str]:
    """The numbers in a sentence: two memories that differ in one are not duplicates (Graphiti's dedupe rule)."""
    return re.findall(r"\d+(?:[.,]\d+)?", text)
