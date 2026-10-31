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

    @property
    def abstained(self) -> bool:
        return bool(self.abstain_reason)


def _stem(word: str) -> str:
    """A crude stem, close to what the full-text index matches: "invoices" and "invoice" share "invoic"."""
    return word[:max(4, len(word) - 2)] if len(word) > 4 else word


def _hits(terms: list[str], text: str) -> int:
    """How many of the request's key terms (by stem) appear in the memory."""
    words = {w for w in re.findall(r"[a-z0-9]+", text.lower())}
    return sum(1 for t in terms if any(w.startswith(_stem(t)) for w in words))


def _clears_floor(terms: list[str], text: str, min_coverage: float) -> bool:
    """A real match, not a shared word: two or more of the request's terms, or (for short requests) enough of them.
    Long, chatty questions ("which version am I running right now?") carry filler terms, so a share alone would
    drop the memory that matches what matters."""
    if not terms:
        return True
    n = _hits(terms, text)
    return n >= 2 or n / len(terms) >= min_coverage


def recall(conn: sqlite3.Connection, query: str, profile: str = "answer", budget_tokens: int = 600, limit: int = 12,
           semantic: list[str] | None = None, scope: str = "global", min_coverage: float = 0.0) -> RecallPacket:
    """semantic: memory ids from the embedder (closest first); they join the keyword matches.
    scope: memories in `global` plus this scope (e.g. "project:Harbor", "client:acme") — one project's or client's
    memories never reach another's answers."""
    kinds = PROFILE_KINDS.get(profile, PROFILE_KINDS["answer"])
    marks = ",".join("?" * len(kinds))
    scopes = tuple(dict.fromkeys(("global", scope or "global")))
    sc = f"scope IN ({','.join('?' * len(scopes))})"
    found: dict[str, dict] = {}
    excluded: list[dict] = []
    history = wants_history(query)
    t_now = now()
    try:
        valid, vargs = _valid_sql(t_now)
        conn.execute(f"SELECT 1 FROM memories WHERE {valid} LIMIT 1", vargs)
    except sqlite3.OperationalError:          # before migration 0021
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
        except sqlite3.OperationalError:      # before migration 0024
            approved = []
        if approved:
            floor = rows(conn.execute(f"SELECT * FROM memories WHERE status='active' AND id IN ({','.join('?' * len(approved))}) "
                                      f"AND {sc} AND {valid}", (*approved, *scopes, *vargs)).fetchall())
        else:
            floor = rows(conn.execute(f"SELECT * FROM memories WHERE status='active' AND kind='preference' AND pinned=0 AND {sc} "
                                      f"AND {valid} ORDER BY updated_at DESC LIMIT ?", (*scopes, *vargs, PREFERENCE_FLOOR)).fetchall())
        for m in floor:
            found.setdefault(m["id"], m)

    terms = key_terms(query)
    if terms:
        match = " OR ".join('"' + t.replace('"', "") + '"' for t in terms)
        try:
            ids = [r[0] for r in conn.execute(
                "SELECT id FROM memories_fts WHERE memories_fts MATCH ? ORDER BY bm25(memories_fts) LIMIT ?", (match, limit * 2))]
        except sqlite3.OperationalError:
            ids = []
        if ids:
            weak = set()
            for m in rows(conn.execute(
                    f"SELECT * FROM memories WHERE id IN ({','.join('?' * len(ids))}) AND kind IN ({marks}) "
                    "AND status IN ('active','superseded')", (*ids, *kinds)).fetchall()):
                if min_coverage and m["id"] not in found and not _clears_floor(terms, m["content"], min_coverage):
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
        base = len(order)
        for n, i in enumerate(semantic):
            order.setdefault(i, base + n)
    ranked = sorted(found.values(), key=lambda m: m["updated_at"], reverse=True)          # newest first…
    ranked.sort(key=lambda m: (-m["pinned"], order.get(m["id"], 999)))                     # …then pinned, then relevance
    ranked += _associated(conn, [m["id"] for m in ranked if m["id"] in order][:4], set(found), kinds, scopes=scopes)
    lines, ids_out, items, used = [], [], [], 0
    budget = budget_tokens * 4
    for m in ranked[:limit]:
        if m.get("_replaced"):                # history question: the old value, labelled as replaced
            line = f"- [{m['kind']}, OLD] {m['content']} (from {m['created_at'][:10]}; replaced on {m.get('_replaced_on', '?')})"
        else:
            line = f"- [{m['kind']}] {m['content']} (since {m['created_at'][:10]}{', linked' if m.get('_linked') else ''})"
        if used + len(line) > budget:
            break
        used += len(line) + 1
        lines.append(line); ids_out.append(m["id"]); items.append(m)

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
    return RecallPacket("\n".join(lines), ids_out, items, used // 4, matched, reason, excluded, history)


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
    except sqlite3.OperationalError:   # database from before migration 0005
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
