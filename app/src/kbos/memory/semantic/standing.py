"""Standing questions per project (M66): questions you keep asking ("what's our hosting stance for Harbor?"), answered
from that scope's memories and approved claims, each line with its source.

    add(conn, scope, question)      a new question (status "new")
    propose_refresh(svc, id)        builds an answer into proposed_* (status "proposed"); the approved answer stays
    approve(conn, id)               swaps the proposal in and remembers its basis (status "current")
    check(svc)                      sleep: a question whose sources changed (or that has no answer yet) gets a proposal
    forget_memory(conn, memory_id)  purge: an erased memory leaves no trace in any answer

Nothing replaces an approved answer without you. AI tools read approved answers (MCP `standing_answers`), never write.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3

from ...storage import activity, new_id, now, rows
from ..metamemory import admission as policy


def add(conn: sqlite3.Connection, scope: str, question: str) -> dict:
    scope, question = (scope or "global").strip(), " ".join((question or "").split())
    if not question:
        raise ValueError("give the question")
    if scope != "global" and not policy.SCOPE.match(scope):
        raise ValueError("scope is global, project:<name> or client:<name>")
    sid = new_id("stq")
    conn.execute("INSERT INTO standing_questions (id, scope, question, created_at, updated_at) VALUES (?,?,?,?,?)",
                 (sid, scope, question, now(), now()))
    return get(conn, sid)


def get(conn: sqlite3.Connection, sid: str) -> dict:
    r = conn.execute("SELECT * FROM standing_questions WHERE id=?", (sid,)).fetchone()
    if not r:
        raise KeyError(sid)
    q = rows([r])[0]
    for k in ("sources", "proposed_sources"):
        q[k] = json.loads(q[k] or "[]")
    return q


def list_questions(conn: sqlite3.Connection, scope: str | None = None) -> list[dict]:
    where, args = ("WHERE scope=?", (scope,)) if scope else ("", ())
    return [get(conn, r[0]) for r in conn.execute(f"SELECT id FROM standing_questions {where} ORDER BY scope, created_at", args)]


def approved(conn: sqlite3.Connection, scope: str) -> list[dict]:
    """Approved answers for a scope (and the global ones): what AI tools and the session-start brief may read."""
    try:
        return [{"id": q["id"], "scope": q["scope"], "question": q["question"], "answer": q["answer"], "sources": q["sources"]}
                for q in list_questions(conn) if q["answer"] and q["scope"] in (scope, "global")]
    except sqlite3.OperationalError:          # database from before migration 0041
        return []


def basis(conn: sqlite3.Connection, ids: list[str]) -> str:
    """The sources' ids and versions: a changed, replaced or forgotten source changes the hash."""
    parts = []
    for i in sorted(ids):
        r = conn.execute("SELECT status, updated_at FROM memories WHERE id=?", (i,)).fetchone() \
            or conn.execute("SELECT status, updated_at FROM claims WHERE id=?", (i,)).fetchone()
        parts.append(f"{i}:{r[0]}:{r[1]}" if r else f"{i}:gone")
    return hashlib.sha1("\n".join(parts).encode()).hexdigest()


def build(svc, q: dict) -> tuple[str, list[str]]:
    """An answer from the scope's memories and the approved claims that match the question, one sourced line each."""
    from . import claims
    conn = svc.db.conn
    lines, ids = [], []
    for c in claims.relevant_claims(conn, q["question"]):
        ids.append(c["id"])
        lines.append(f"- {c['statement']} [claim {c['id']}, {len(c['sources'])} sources]"
                     + "".join(f" · exception ({e['scope'] if e['scope'] != 'global' else 'one-off'}): {e['text']}"
                               for e in c.get("exceptions") or []))
    packet = svc.memory.recall(q["question"], scope=q["scope"])
    for m in packet.items:
        if m["id"] not in ids:
            ids.append(m["id"])
            lines.append(f"- {m['content']} [{m['kind']} {m['id']}]")
    return "\n".join(lines), ids


def propose_refresh(svc, sid: str) -> dict:
    q = get(svc.db.conn, sid)
    text, ids = build(svc, q)
    svc.db.conn.execute("UPDATE standing_questions SET proposed_answer=?, proposed_sources=?, status='proposed', updated_at=? "
                        "WHERE id=?", (text, json.dumps(ids), now(), sid))
    return get(svc.db.conn, sid)


def approve(conn: sqlite3.Connection, sid: str) -> dict:
    q = get(conn, sid)
    if q["status"] != "proposed":
        raise ValueError("nothing to approve: refresh it first (kbos standing refresh <id>)")
    conn.execute("UPDATE standing_questions SET answer=proposed_answer, sources=proposed_sources, basis_hash=?, "
                 "proposed_answer='', proposed_sources='[]', status='current', updated_at=? WHERE id=?",
                 (basis(conn, q["proposed_sources"]), now(), sid))
    activity(conn, "standing", f"standing answer approved · {q['question'][:80]}", {"id": sid})
    return get(conn, sid)


def check(svc) -> list[dict]:
    """Sleep: questions without an answer, or whose sources changed or gained new ones, get a proposal to review."""
    conn = svc.db.conn
    try:
        qs = list_questions(conn)
    except sqlite3.OperationalError:          # database from before migration 0041
        return []
    proposed = []
    for q in qs:
        if q["status"] == "proposed":
            continue
        text, ids = build(svc, q)
        if q["answer"] and basis(conn, q["sources"]) == q["basis_hash"] and set(ids) == set(q["sources"]):
            continue
        if not text and not q["answer"]:
            continue
        conn.execute("UPDATE standing_questions SET proposed_answer=?, proposed_sources=?, status='proposed', updated_at=? "
                     "WHERE id=?", (text, json.dumps(ids), now(), q["id"]))
        proposed.append(get(conn, q["id"]))
    return proposed


def forget_memory(conn: sqlite3.Connection, memory_id: str) -> int:
    """A purged memory: drop it from every answer it backed. The answer's text quoted it, so that answer is cleared and
    the question goes back to "stale" for a fresh proposal you approve."""
    try:
        qs = list_questions(conn)
    except sqlite3.OperationalError:          # database from before migration 0041
        return 0
    touched = 0
    for q in qs:
        in_answer, in_proposal = memory_id in q["sources"], memory_id in q["proposed_sources"]
        if not (in_answer or in_proposal):
            continue
        touched += 1
        if in_answer:
            conn.execute("UPDATE standing_questions SET answer='', sources='[]', basis_hash='', status='stale', updated_at=? "
                         "WHERE id=?", (now(), q["id"]))
        if in_proposal:
            conn.execute("UPDATE standing_questions SET proposed_answer='', proposed_sources='[]', "
                         "status=CASE WHEN status='proposed' THEN 'stale' ELSE status END, updated_at=? WHERE id=?",
                         (now(), q["id"]))
    return touched
