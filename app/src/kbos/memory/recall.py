"""Recall: find the few memories that matter for this request and pack them into a token budget.

Profiles (Harness the Memory: answering and acting need different context):
  answer — preferences, facts, decisions, relevant threads (broad)
  act    — only preferences/commitments + approved skills (narrow; less distraction for tool use)
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field

from ..knowledge.search import key_terms
from ..storage import rows

PROFILE_KINDS = {
    "answer": ("preference", "fact", "decision", "thread", "commitment", "note"),
    "act": ("preference", "commitment"),
}
PREFERENCE_FLOOR = 3   # newest preferences always included; the rest only when they match the request (pin one to always send it)


@dataclass
class RecallPacket:
    text: str = ""
    ids: list[str] = field(default_factory=list)
    items: list[dict] = field(default_factory=list)
    tokens: int = 0


def recall(conn: sqlite3.Connection, query: str, profile: str = "answer", budget_tokens: int = 600, limit: int = 12,
           semantic: list[str] | None = None) -> RecallPacket:
    """semantic: memory ids from the embedder (closest first); they join the keyword matches."""
    kinds = PROFILE_KINDS.get(profile, PROFILE_KINDS["answer"])
    marks = ",".join("?" * len(kinds))
    found: dict[str, dict] = {}

    # Always: pinned memories, plus a floor of the newest few preferences (they shape tone and format). Every other
    # preference has to match the request like any memory, or hundreds of them would fill the budget every time.
    for m in rows(conn.execute(
            f"SELECT * FROM memories WHERE status='active' AND kind IN ({marks}) AND pinned=1 ORDER BY updated_at DESC LIMIT ?",
            (*kinds, limit)).fetchall()):
        found[m["id"]] = m
    if "preference" in kinds:
        for m in rows(conn.execute("SELECT * FROM memories WHERE status='active' AND kind='preference' AND pinned=0 "
                                   "ORDER BY updated_at DESC LIMIT ?", (PREFERENCE_FLOOR,)).fetchall()):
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
            for m in rows(conn.execute(
                    f"SELECT * FROM memories WHERE id IN ({','.join('?' * len(ids))}) AND status='active' AND kind IN ({marks})",
                    (*ids, *kinds)).fetchall()):
                found.setdefault(m["id"], m)
            order = {i: n for n, i in enumerate(ids)}
        else:
            order = {}
    else:
        order = {}

    if semantic:
        extra = [i for i in semantic if i not in found]
        if extra:
            for m in rows(conn.execute(f"SELECT * FROM memories WHERE id IN ({','.join('?' * len(extra))}) AND status='active' "
                                       f"AND kind IN ({marks})", (*extra, *kinds)).fetchall()):
                found[m["id"]] = m
        base = len(order)
        for n, i in enumerate(semantic):
            order.setdefault(i, base + n)
    ranked = sorted(found.values(), key=lambda m: m["updated_at"], reverse=True)          # newest first…
    ranked.sort(key=lambda m: (-m["pinned"], order.get(m["id"], 999)))                     # …then pinned, then relevance
    ranked += _associated(conn, [m["id"] for m in ranked if m["id"] in order][:4], set(found), kinds)
    lines, ids_out, items, used = [], [], [], 0
    budget = budget_tokens * 4
    for m in ranked[:limit]:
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

    return RecallPacket("\n".join(lines), ids_out, items, used // 4)


def _associated(conn: sqlite3.Connection, hits: list[str], have: set[str], kinds: tuple[str, ...], min_weight: float = 0.5,
                limit: int = 3) -> list[dict]:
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
                            f"AND kind IN ({','.join('?' * len(kinds))})", (*ids, *kinds)).fetchall())
    for m in out:
        m["_linked"] = True
    return out


def strengthen(conn: sqlite3.Connection, ids: list[str], step: float = 0.05, cap: float = 1.0) -> int:
    """Hebbian: memories recalled together for one request wire together a little more (new pairs start weak)."""
    from ..storage import now
    n = 0
    for i, a in enumerate(ids[:8]):
        for b in ids[i + 1:8]:
            x, y = sorted((a, b))
            cur = conn.execute("SELECT weight FROM associations WHERE a=? AND b=?", (x, y)).fetchone()
            if cur:
                conn.execute("UPDATE associations SET weight=?, updated_at=? WHERE a=? AND b=?", (min(cap, cur[0] + step), now(), x, y))
            else:
                conn.execute("INSERT INTO associations (a, b, weight, reason, created_at, updated_at) VALUES (?,?,?,?,?,?)",
                             (x, y, step * 2, "recalled together", now(), now()))
            n += 1
    return n
