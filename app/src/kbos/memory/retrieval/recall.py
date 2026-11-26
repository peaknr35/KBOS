"""Recall: find the few memories that matter for this request and pack them into a token budget.

Profiles (Harness the Memory: answering and acting need different context):
  answer — preferences, facts, decisions, relevant threads (broad)
  act    — only preferences/commitments + approved skills (narrow; less distraction for tool use)
"""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass, field

from ...knowledge.search import key_terms
from ...storage import now, rows
from ..metamemory.admission import search_words
from ...storage.db import DBOperationalError

PROFILE_KINDS = {
    "answer": ("preference", "fact", "decision", "thread", "commitment", "note"),
    "act": ("preference", "commitment"),
}
PREFERENCE_FLOOR = 3   # newest preferences always included; the rest only when they match the request (pin one to always send it)
# A question about the past ("what did we use before", "how has the price changed") may see replaced memories; any
# other question sees only what is current (RD-Forget: keep history stored, control when it is used).
HISTORY = re.compile(r"(?i)\b(used to|before|previously|formerly|originally|history of|in the past|back then|"
                     r"(what|how) (has|have|did) .{0,40}\bchange|changed|old (one|value|price|address|name)|was it|were we)\b")
EXCLUDED_MAX = 20      # exclusion reasons kept per recall (the trace's "why not")


def wants_history(query: str) -> bool:
    return bool(HISTORY.search(query or ""))


def _valid_sql(now_iso: str) -> tuple[str, tuple]:
    """In force now: not before valid_from, not after valid_until (both optional)."""
    return ("(COALESCE(valid_until,'')='' OR valid_until >= substr(?, 1, length(valid_until))) AND "
            "(COALESCE(valid_from,'')='' OR valid_from <= substr(?, 1, length(valid_from)))", (now_iso, now_iso))


@dataclass
class RecallPacket:
    text: str = ""
    ids: list[str] = field(default_factory=list)
    items: list[dict] = field(default_factory=list)
    tokens: int = 0
    matched_ids: list[str] = field(default_factory=list)   # matched THIS request (keyword/meaning): the only ones that may wire together
    abstain_reason: str = ""            # set when nothing cleared the relevance floor: "memory: nothing reliable" (M29)
    excluded: list[dict] = field(default_factory=list)   # matched but not admissible here: {id, reason} (M32)
    history: bool = False               # the question asked about the past, so replaced memories were eligible
    disputed: list[str] = field(default_factory=list)    # unresolved contradictions that match: shown labelled, never as settled (M56)

    @property
    def abstained(self) -> bool:
        return bool(self.abstain_reason)


def _stem(word: str) -> str:
    """A crude stem, close to what the full-text index matches: "invoices" and "invoice" share "invoic"."""
    return word[:max(4, len(word) - 2)] if len(word) > 4 else word


def _hits(terms: list[str], text: str) -> int:
    """How many of the request's key terms (by stem) appear in the memory."""
    words = {w for w in re.findall(r"[^\W_]+", text.lower())}   # any script (M74): "Zürich", "Peña"
    return sum(1 for t in terms if any(w.startswith(_stem(t)) for w in words))


def _clears_floor(terms: list[str], text: str, min_coverage: float) -> bool:
    """A real match, not a shared word: two or more of the request's terms, or (for short requests) enough of them.
    Long, chatty questions ("which version am I running right now?") carry filler terms, so a share alone would
    drop the memory that matches what matters."""
    if not terms:
        return True
    n = _hits(terms, text)
    return n >= 2 or n / len(terms) >= min_coverage


RRF_K = 60   # rank fusion constant, the same as knowledge/search.py


def recall(conn: sqlite3.Connection, query: str, profile: str = "answer", budget_tokens: int = 600, limit: int = 12,
           semantic: list[str] | None = None, scope: str = "global", min_coverage: float = 0.0, decay: bool = False,
           confirm_after_days: int = 0) -> RecallPacket:
    """semantic: memory ids from the embedder (closest first); they join the keyword matches.
    confirm_after_days: a fact not confirmed for longer is still used, marked "unconfirmed since <date>" (M60).
    scope: memories in `global` plus this scope (e.g. "project:Harbor", "client:acme") — one project's or client's
    memories never reach another's answers."""
    kinds = PROFILE_KINDS.get(profile, PROFILE_KINDS["answer"])
    marks = ",".join("?" * len(kinds))
    scopes = tuple(dict.fromkeys(("global", scope or "global")))
    sc = f"scope IN ({','.join('?' * len(scopes))})"
    found: dict[str, dict] = {}
    excluded: list[dict] = []
    disputed: list[dict] = []
    history = wants_history(query)
    t_now = now()
    try:
        valid, vargs = _valid_sql(t_now)
        conn.execute(f"SELECT 1 FROM memories WHERE {valid} LIMIT 1", vargs)
    except DBOperationalError:          # before migration 0021
        valid, vargs = "1=1", ()

    # Always: pinned memories, plus a floor of the newest few preferences (they shape tone and format). Every other
    # preference has to match the request like any memory, or hundreds of them would fill the budget every time.
    for m in rows(conn.execute(
            f"SELECT * FROM memories WHERE status='active' AND kind IN ({marks}) AND pinned=1 AND {sc} AND {valid} "
            "ORDER BY updated_at DESC LIMIT ?", (*kinds, *scopes, *vargs, limit)).fetchall()):
        found[m["id"]] = m
    if "preference" in kinds:
        try:                                  # the preferences you approved into your owner model (M38), when there are any
            from ..semantic.owner_model import preference_memory_ids
            approved = preference_memory_ids(conn)[: PREFERENCE_FLOOR * 3]
        except DBOperationalError:      # before migration 0024
            approved = []
        newest = []
        if approved:
            for m in rows(conn.execute(f"SELECT * FROM memories WHERE status='active' AND id IN ({','.join('?' * len(approved))}) "
                                       f"AND {sc} AND {valid}", (*approved, *scopes, *vargs)).fetchall()):
                found.setdefault(m["id"], m)
        else:                                 # the newest few: only when nothing matches the request (added below, M56)
            newest = rows(conn.execute(f"SELECT * FROM memories WHERE status='active' AND kind='preference' AND pinned=0 AND {sc} "
                                       f"AND {valid} ORDER BY updated_at DESC LIMIT ?", (*scopes, *vargs, PREFERENCE_FLOOR)).fetchall())
    else:
        newest = []

    terms = key_terms(query)
    if terms:
        match = " OR ".join('"' + t.replace('"', "") + '"' for t in terms)
        try:
            ids = [r[0] for r in conn.execute(
                "SELECT id FROM memories_fts WHERE memories_fts MATCH ? ORDER BY bm25(memories_fts) LIMIT ?", (match, limit * 2))]
        except DBOperationalError:
            ids = []
        if ids:
            for m in rows(conn.execute(
                    f"SELECT * FROM memories WHERE id IN ({','.join('?' * len(ids))}) AND kind IN ({marks}) AND status='conflict' "
                    f"AND {sc}", (*ids, *kinds, *scopes)).fetchall()):
                disputed.append(m)            # an open contradiction: the model must see it as one, not as a fact
            weak = set()
            for m in rows(conn.execute(
                    f"SELECT * FROM memories WHERE id IN ({','.join('?' * len(ids))}) AND kind IN ({marks}) "
                    "AND status IN ('active','superseded')", (*ids, *kinds)).fetchall()):
                said = f"{m['content']} {search_words(m['subject'] or '')}"     # "where do I live" ↔ "I moved to Berlin"
                if min_coverage and m["id"] not in found and not _clears_floor(terms, said, min_coverage):
                    weak.add(m["id"])         # shares a word, not the request: below the floor (M29)
                    continue
                why = _inadmissible(m, scopes, history, t_now)
                if why:                       # matches the request but may not be used here (M32): say why, use nothing
                    weak.add(m["id"])
                    if len(excluded) < EXCLUDED_MAX:
                        excluded.append({"id": m["id"], "reason": why})
                    continue
                if m["status"] == "superseded":
                    m["_replaced"] = True
                found.setdefault(m["id"], m)
            order = {i: n for n, i in enumerate(ids) if i not in weak}
        else:
            order = {}
    else:
        order = {}

    # What each matched memory replaced. A replaced memory leaves the search index, so it's found through its
    # successor: used only when the question asks about the past, otherwise listed as excluded ("superseded").
    for mid in [i for i in order if i in found and not found[i].get("_replaced")]:
        prev, hops = found[mid], 0
        while prev.get("supersedes") and hops < 3:
            old = rows(conn.execute(f"SELECT * FROM memories WHERE id=? AND status='superseded' AND kind IN ({marks}) AND {sc}",
                                    (prev["supersedes"], *kinds, *scopes)).fetchall())
            if not old:
                break
            old = old[0]
            if history:
                old["_replaced"], old["_replaced_on"] = True, prev["created_at"][:10]
                found.setdefault(old["id"], old)
                order.setdefault(old["id"], order[mid] + 0.5)
            elif len(excluded) < EXCLUDED_MAX:
                excluded.append({"id": old["id"], "reason": "superseded"})
            prev, hops = old, hops + 1

    if semantic:
        extra = [i for i in semantic if i not in found]
        if extra:
            for m in rows(conn.execute(f"SELECT * FROM memories WHERE id IN ({','.join('?' * len(extra))}) AND status='active' "
                                       f"AND kind IN ({marks}) AND {sc} AND {valid}", (*extra, *kinds, *scopes, *vargs)).fetchall()):
                found[m["id"]] = m
        # one ranking from both lists (RRF, as documents use): a close meaning match no longer waits behind every
        # keyword match, and a memory both lists find rises to the top
        fused: dict[str, float] = {}
        for i, r in order.items():
            fused[i] = fused.get(i, 0.0) + 1.0 / (RRF_K + r + 1)
        for n, i in enumerate(semantic):
            fused[i] = fused.get(i, 0.0) + 1.0 / (RRF_K + n + 1)
        order = {i: pos for pos, i in enumerate(sorted(fused, key=lambda i: -fused[i]))}
    if not any(i in found for i in order) and not disputed:
        for m in newest:                      # nothing matched: the newest preferences shape tone and format
            found.setdefault(m["id"], m)      # (when something did match, they'd only crowd it: "where do I live" + emails)
    ranked = sorted(found.values(), key=lambda m: m["updated_at"], reverse=True)          # newest first…
    ranked.sort(key=lambda m: (-m["pinned"], order.get(m["id"], 999)))                     # …then pinned, then relevance
    if decay:                                 # M59: relevance x freshness by kind x how it has helped
        ranked.sort(key=lambda m: (-m["pinned"], -decayed_score(m, order.get(m["id"], 999), t_now)))
    ranked += _associated(conn, [m["id"] for m in ranked if m["id"] in order][:4], set(found), kinds, scopes=scopes)
    lines, ids_out, items, used = [], [], [], 0
    budget = budget_tokens * 4
    contested = _rivals_of(conn, [d["id"] for d in disputed])    # settled memories an open conflict disputes
    from ..metamemory.confirm import unconfirmed_ids
    stale = unconfirmed_ids(conn, [m["id"] for m in ranked[:limit] if m.get("status") == "active"], confirm_after_days)
    for m in ranked[:limit]:
        said = m["content"]
        if m.get("_replaced"):                # history question: the old value, labelled as replaced
            line = f"- [{m['kind']}, OLD] {m['content']} (from {m['created_at'][:10]}; replaced on {m.get('_replaced_on', '?')})"
        elif m["id"] in contested:
            line = f"- [{m['kind']}, DISPUTED] {m['content']} (since {m['created_at'][:10]}; a newer memory contradicts it)"
        else:
            label = (f"{m['kind']}, exception" if m.get("subject") == "exception"          # M66: a one-off, not the rule
                     else f"{m['kind']}, COUNTERFACTUAL" if m.get("subject") == "counterfactual"   # M67: a road not taken
                     else m["kind"])
            # "I left Contoso and joined Fabrikam" is current, but it names the value it replaced: a question about
            # now gets the sentence with that value left out (a question about the past gets it whole).
            olds = [] if history or asks_about_past(query) else [
                v for v in _replaced_values(conn, m) if not _names(query, v)]     # the question names it: hand it whole
            said = without_replaced(m["content"], m.get("value") or "", olds)
            line = (f"- [{label}] {said} (since {m['created_at'][:10]}{', linked' if m.get('_linked') else ''}"
                    + (f"; unconfirmed since {stale[m['id']]}" if m["id"] in stale else "")
                    + ("; the value it replaced is left out: ask about the past to see it" if said != m["content"] else "") + ")")
        if used + len(line) > budget:
            break
        used += len(line) + 1
        m["said"] = said        # what this request is handed; `content` stays as stored. Callers that print items use this.
        lines.append(line); ids_out.append(m["id"]); items.append(m)
    disputed_ids = []
    for m in disputed:
        line = (f"- [{m['kind']}, DISPUTED] {m['content']} (said {m['created_at'][:10]}; contradicts an older memory and is not "
                "settled: ask which is right)")
        if used + len(line) > budget:
            break
        used += len(line) + 1
        lines.append(line); disputed_ids.append(m["id"])

    if profile == "act":
        skills = rows(conn.execute(
            """SELECT s.name, v.body FROM skills s JOIN skill_versions v ON v.skill_id=s.id
               WHERE v.approved=1 AND v.version=(SELECT MAX(version) FROM skill_versions WHERE skill_id=s.id AND approved=1)""").fetchall())
        for sk in skills:
            if terms and not any(t in (sk["name"] + " " + sk["body"]).lower() for t in terms):
                continue
            line = f"- [skill] {sk['name']}: {sk['body'][:300]}"
            if used + len(line) > budget:
                break
            used += len(line)
            lines.append(line)

    matched = [m["id"] for m in items if m["id"] in order and not m.get("_linked") and not m.get("_replaced")]
    reason = ""
    if min_coverage and terms and not matched:
        reason = "no memory matches this request well enough"   # say so, instead of padding with weak matches
    if reason and disputed_ids:
        reason = ""                           # an open contradiction matches: say so rather than "nothing"
    return RecallPacket("\n".join(lines), ids_out, items, used // 4, matched, reason, excluded, history, disputed_ids)


# How fast a memory's pull fades with age, by kind (days to half). Pinned memories and claims never fade (M59).
HALF_LIFE_DAYS = {"thread": 14, "commitment": 30, "note": 60, "decision": 180, "fact": 365, "preference": 365}


def decayed_score(m: dict, rank: float, t_now: str) -> float:
    """Relevance (the rank in this recall) weighed by freshness and by how the memory has helped before:
    1/(1+rank) x (0.6 + 0.4 x 0.5^(age/half-life)) x (1 + 0.1 helped - 0.15 hurt, each capped at 5)."""
    from datetime import datetime
    try:
        age = max(0.0, (datetime.fromisoformat(t_now) - datetime.fromisoformat(m.get("updated_at") or m["created_at"])).days)
    except (ValueError, TypeError, KeyError):
        age = 0.0
    fresh = 1.0 if m.get("pinned") else 0.5 ** (age / HALF_LIFE_DAYS.get(m.get("kind", ""), 180))
    helped, hurt = min(int(m.get("helped") or 0), 5), min(int(m.get("hurt") or 0), 5)
    return (1.0 / (1.0 + rank)) * (0.6 + 0.4 * fresh) * (1.0 + 0.1 * helped - 0.15 * hurt)


EARLIER = "[earlier value]"
# A question about the past that HISTORY does not catch ("did I ever work at Contoso", "what was my last job"): it
# is handed the sentence whole. Wider than HISTORY on purpose: this one only decides masking, never which memories match.
PAST_ASK = re.compile(r"(?i)\b(ever|did (i|we)|(was|were) (my|our|i|we)|last|earlier|prior|former|formerly|"
                      r"old \w+|at the time)\b")
# The words that tie a value to "this is what changed": only a value shortly after one of them (same clause) is masked.
_CUE = (r"(?:(?<!\w)(?:left|leaving|quit|quitting|resigned from|no longer|not|no more|from|instead of|rather than|"
        r"used to|after|stopped|dropped|ditched|replaced|formerly|previously|away from|out of|was|were|sold|traded in|"
        r"gave up|given up|rid of|cancell?ed|retired|abandoned|closed|ended|removed|swapped|switched)(?!\w)|n['’]t(?!\w))")
_GAP = r"(?:[^\w,;:.!?]+[\w'’\-]+){0,4}?[^\w,;:.!?]+"      # up to four words, never across a clause break
# Somebody else's clause ("my sister still lives in Cork", "and she left Cork"): their fact, not the replaced one.
# "My employer is no longer Contoso" is your own fact, so a subject followed by is/are/was does not count.
_OTHER = re.compile(r"(?i)(?:^|\b(?:and|but|while|whereas|though|although|so|yet|where|because)\s)\s*"
                    r"(?:he|she|they|(?:my|our|his|her|their)\s+[\w'’\-]+)\s+(?!(?:is|are|was|were|isn['’]t|aren['’]t|wasn['’]t)\b)"
                    r"(?!.*\b(?:I|we)\b)", re.S)


def asks_about_past(query: str) -> bool:
    return bool(HISTORY.search(query or "") or PAST_ASK.search(query or ""))


def _clean(old: str) -> str:
    return re.sub(r"\s*\(against\)$", "", (old or "").strip().lower())


def _names(query: str, old: str) -> bool:
    """The question itself says the replaced value ("did I work at Contoso")."""
    old = _clean(old)
    return len(old) >= 2 and bool(re.search(rf"(?<!\w){re.escape(old)}(?!\w)", query or "", re.I))


def without_replaced(content: str, value: str, old_values: list[str]) -> str:
    """The sentence with each replaced value masked: "I left Contoso and joined Fabrikam" -> "I left [earlier value]
    and joined Fabrikam". The stored memory is unchanged; only what a question about now is handed. Only a mention
    tied to the change is masked (shortly after left / no longer / not / from / after …, in the same clause, and not
    in a clause about somebody else): "my sister still lives in Cork" stays. When the sentence writes the value with
    a capital, only capitalised mentions count ("Go" the employer, not "I go"). An old value that is part of the
    current one ("York" in "New York") is never masked."""
    current = (value or "").lower()
    spans: list[tuple[int, int]] = []
    for old in dict.fromkeys(old_values):
        old = _clean(old)
        if len(old) < 2 or old == current or re.search(rf"(?<!\w){re.escape(old)}(?!\w)", current):
            continue
        words = r"\W+".join(re.escape(w) + r"(?:e?s)?" for w in old.split())      # values are kept singular
        hits = list(re.finditer(rf"{_CUE}{_GAP}(?P<v>{words})(?!\w)", content, flags=re.I))
        if any(h.group("v")[:1].isupper() for h in re.finditer(rf"(?<!\w)(?P<v>{words})(?!\w)", content, flags=re.I)):
            hits = [h for h in hits if h.group("v")[:1].isupper()]
        for h in hits:
            clause = re.split(r"[,;:.!?]", content[:h.start()])[-1]
            if not _OTHER.search(clause):
                spans.append(h.span("v"))
    end = len(content) + 1
    for a, b in sorted(set(spans), reverse=True):
        if b <= end:                          # two old values can share words: mask a stretch once
            content, end = content[:a] + EARLIER + content[b:], a
    return content


def _replaced_values(conn: sqlite3.Connection, m: dict, hops: int = 3) -> list[str]:
    """The values of the memories this one replaced (and the ones those replaced), for the same predicate."""
    if not m.get("predicate") or m.get("status") != "active":
        return []
    out, ids, seen = [], [m["id"]], {m["id"]}
    for _ in range(hops):
        if not ids:
            break
        marks = ",".join("?" * len(ids))
        try:
            olds = rows(conn.execute(f"SELECT id, value FROM memories WHERE status='superseded' AND predicate=? "
                                     f"AND superseded_by IN ({marks})", (m["predicate"], *ids)).fetchall())
        except DBOperationalError:      # before the predicate / superseded_by columns
            return out
        olds = [o for o in olds if o["id"] not in seen]
        seen.update(o["id"] for o in olds)
        out += [o["value"] for o in olds if o["value"]]
        ids = [o["id"] for o in olds]
    return out


def _rivals_of(conn: sqlite3.Connection, conflict_ids: list[str]) -> set[str]:
    if not conflict_ids:
        return set()
    return {r[0] for r in conn.execute(
        f"SELECT source_id FROM memory_sources WHERE source_type='conflicts_with' AND memory_id IN ({','.join('?' * len(conflict_ids))})",
        conflict_ids)}


def in_force_on(m: dict, day: str) -> bool:
    """Was this memory in force on `day` (YYYY-MM-DD)? From valid_from (else when it was recorded) until valid_until.
    A replacement time ends it that day; a date you set yourself ("valid until 2026-12-31") includes the day."""
    start = (m.get("valid_from") or m["created_at"])[:10]
    if start > day:
        return False
    end = m.get("valid_until") or ""
    if not end:
        return True
    return end[:10] > day if len(end) > 10 else end >= day


def known_on(m: dict, day: str) -> bool:
    """Did KBOS hold this as current on `day`? Recorded by then, and not yet replaced (expired_at, system time)."""
    return m["created_at"][:10] <= day and (not m.get("expired_at") or m["expired_at"][:10] > day)


def recall_as_of(conn: sqlite3.Connection, query: str, as_of: str, profile: str = "answer", scope: str = "global",
                 limit: int = 12, known: bool = False) -> RecallPacket:
    """What was true on a past date (M56): current and replaced memories, kept only if in force that day (world time:
    valid_from/valid_until). known=True asks the other clock instead: what KBOS believed that day (created_at /
    expired_at), e.g. before a late correction arrived. Nothing by then = an empty packet that says so."""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}.*", as_of or ""):
        raise ValueError(f"{as_of}: use a date like 2026-03-01")
    day = as_of[:10]
    kinds = PROFILE_KINDS.get(profile, PROFILE_KINDS["answer"])
    scopes = tuple(dict.fromkeys(("global", scope or "global")))
    pool = rows(conn.execute(
        f"SELECT * FROM memories WHERE status IN ('active','superseded','closed') AND kind IN ({','.join('?' * len(kinds))}) "
        f"AND scope IN ({','.join('?' * len(scopes))})", (*kinds, *scopes)).fetchall())
    terms = key_terms(query)
    scored = [(_hits(terms, f"{m['content']} {search_words(m.get('subject') or '')}"), m) for m in pool if (known_on(m, day) if known else in_force_on(m, day))]
    scored = [(n, m) for n, m in scored if n or not terms]
    scored.sort(key=lambda x: (-x[0], x[1]["created_at"]))
    items = [m for _, m in scored[:limit]]
    label = f"known on {day}" if known else f"as of {day}"
    lines = [f"- [{m['kind']}, {label}] {m['content']} (recorded {m['created_at'][:10]}"
             f"{'; later replaced' if m['status'] == 'superseded' else ''})" for m in items]
    text = "\n".join(lines)
    return RecallPacket(text, [m["id"] for m in items], items, len(text) // 4, [m["id"] for m in items],
                        "" if items else f"no memory was {'held' if known else 'in force'} on {day}", [], True)


def _inadmissible(m: dict, scopes: tuple[str, ...], history: bool, t_now: str) -> str:
    """Why a memory that matches the request may not be used for it (The Right Memory in the Wrong Context): another
    scope's, out of force, or replaced. "" when it may be used."""
    if m["scope"] not in scopes:
        return "scope"
    if m["status"] == "superseded" and not history:
        return "superseded"
    until, start = (m.get("valid_until") or ""), (m.get("valid_from") or "")
    if until and until < t_now[:len(until)] and not history:
        return "expired"
    if start and start > t_now[:len(start)]:
        return "not_yet"
    return ""


def _associated(conn: sqlite3.Connection, hits: list[str], have: set[str], kinds: tuple[str, ...], min_weight: float = 0.5,
                limit: int = 3, scopes: tuple[str, ...] = ("global",)) -> list[dict]:
    """Associative recall: memories strongly wired (synapses, neuro/sleep.py) to the best matches come along."""
    if not hits:
        return []
    marks = ",".join("?" * len(hits))
    try:
        pairs = conn.execute(f"SELECT a, b FROM associations WHERE weight >= ? AND (a IN ({marks}) OR b IN ({marks})) "
                             "ORDER BY weight DESC LIMIT 20", (min_weight, *hits, *hits)).fetchall()
    except DBOperationalError:   # database from before migration 0005
        return []
    ids = [x for a, b in pairs for x in (a, b) if x not in have and x not in hits]
    ids = list(dict.fromkeys(ids))[:limit]
    if not ids:
        return []
    out = rows(conn.execute(f"SELECT * FROM memories WHERE id IN ({','.join('?' * len(ids))}) AND status='active' "
                            f"AND kind IN ({','.join('?' * len(kinds))}) AND scope IN ({','.join('?' * len(scopes))})",
                            (*ids, *kinds, *scopes)).fetchall())
    for m in out:
        m["_linked"] = True
    return out
