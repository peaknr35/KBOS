"""Reconsolidation: learn from how an attempt turned out, not from what was retrieved together (M29).

Co-retrieval is not proof that two memories belong together. So links between the memories an answer used grow only
after a good outcome, and shrink a little after a bad one; a bad outcome also marks the memories it relied on as
possibly stale (sleep turns a high-trust one into a review insight). Content is never changed here: only links,
counters and marks, so every step is visible and reversible."""

from __future__ import annotations

import sqlite3

from ...storage import now

GROW = 0.05
SHRINK = 0.05
CAP = 1.0


def _pairs(ids: list[str]) -> list[tuple[str, str]]:
    ids = list(dict.fromkeys(ids))[:8]
    return [tuple(sorted((a, b))) for i, a in enumerate(ids) for b in ids[i + 1:]]


def grow(conn: sqlite3.Connection, ids: list[str], step: float = GROW) -> int:
    n = 0
    for a, b in _pairs(ids):
        cur = conn.execute("SELECT weight FROM associations WHERE a=? AND b=?", (a, b)).fetchone()
        if cur:
            conn.execute("UPDATE associations SET weight=?, updated_at=? WHERE a=? AND b=?", (min(CAP, cur[0] + step), now(), a, b))
        else:
            conn.execute("INSERT INTO associations (a, b, weight, reason, created_at, updated_at) VALUES (?,?,?,?,?,?)",
                         (a, b, step * 2, "helped an answer together", now(), now()))
        n += 1
    return n


def shrink(conn: sqlite3.Connection, ids: list[str], step: float = SHRINK) -> int:
    n = 0
    for a, b in _pairs(ids):
        n += conn.execute("UPDATE associations SET weight=MAX(0, weight-?), updated_at=? WHERE a=? AND b=?",
                          (step, now(), a, b)).rowcount
    return n


def learn(conn: sqlite3.Connection, used: list[str], good: bool, reason: str = "") -> dict:
    """`used` = the memories the answer actually relied on (matched AND the answer stood on evidence).
    Good → links among them grow, each `helped` +1. Bad → links shrink, each `hurt` +1 and marked possibly stale."""
    used = [i for i in dict.fromkeys(used) if i]
    if not used:
        return {"memories": 0, "links": 0}
    marks = ",".join("?" * len(used))
    if good:
        links = grow(conn, used)
        conn.execute(f"UPDATE memories SET helped=helped+1 WHERE id IN ({marks})", used)
    else:
        links = shrink(conn, used)
        conn.execute(f"UPDATE memories SET hurt=hurt+1, stale_reason=? WHERE id IN ({marks})",
                     ((reason or "an answer that used it was marked wrong")[:300], *used))
    return {"memories": len(used), "links": links}


def stale_candidates(conn: sqlite3.Connection, min_hurt: int = 1, limit: int = 20) -> list[dict]:
    """High-trust active memories that took part in bad answers: what sleep turns into review insights."""
    from ...storage import rows
    return rows(conn.execute("SELECT id, content, trust, helped, hurt, stale_reason FROM memories WHERE status='active' "
                             "AND trust='high' AND hurt >= ? AND hurt > helped ORDER BY hurt DESC LIMIT ?",
                             (min_hurt, limit)).fetchall())
