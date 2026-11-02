"""Approved answers (M57): answers you signed off as the official one.

A business trusts the answers it approved. Asked again (in other words too), KBOS gives the approved answer, labelled
"approved by you on <date>", with its sources, instead of searching and writing a new one. When a document it cites
has changed since you approved it, the answer is not served: it needs your re-check (`stale`).

Only a person approves: `approve()` is called from the CLI, the dashboard and the API, never from an agent tool, a
worker or MCP (MCP can only list them). Proposals come from you ("make this the official answer") or from a
troubleshooting outcome (M58).
"""

from __future__ import annotations

import json

from ..storage import new_id, now, row, rows
from .search import key_terms

MATCH = 0.75   # share of key terms two wordings of a question must share (set on the eval cases, M57)


def _norm(question: str) -> str:
    return " ".join(sorted(set(key_terms(question))))


def _similar(a: str, b: str) -> float:
    ta, tb = set(a.split()), set(b.split())
    return len(ta & tb) / len(ta | tb) if ta and tb else 0.0


def _hashes(conn, citations: list[dict]) -> dict:
    ids = sorted({c["document_id"] for c in citations if c.get("document_id")})
    if not ids:
        return {}
    return {r[0]: r[1] for r in conn.execute(
        f"SELECT id, content_hash FROM documents WHERE id IN ({','.join('?' * len(ids))})", ids)}


def propose(conn, question: str, answer: str, citations: list[dict] | None = None, from_answer_id: str | None = None) -> dict:
    """A candidate official answer, waiting for you."""
    if not question.strip() or not answer.strip():
        raise ValueError("an approved answer needs a question and an answer")
    aid, cits = new_id("apa"), citations or []
    conn.execute("""INSERT INTO approved_answers (id, question, norm, answer, citations, doc_hashes, status, created_at, from_answer_id)
                    VALUES (?,?,?,?,?,?,?,?,?)""",
                 (aid, question.strip(), _norm(question), answer.strip(), json.dumps(cits), json.dumps(_hashes(conn, cits)),
                  "proposed", now(), from_answer_id))
    return get(conn, aid)


def from_answer(conn, answer_id: str) -> dict:
    """Propose a chat answer (an assistant message) as the official one, with the question that led to it."""
    msg = row(conn.execute("SELECT * FROM messages WHERE id=? AND role='assistant'", (answer_id,)).fetchone())
    if not msg:
        raise KeyError(f"no answer {answer_id}")
    q = conn.execute("SELECT content FROM messages WHERE conversation_id=? AND role='user' AND created_at<=? "
                     "ORDER BY created_at DESC LIMIT 1", (msg["conversation_id"], msg["created_at"])).fetchone()
    if not q:
        raise KeyError(f"no question found for {answer_id}")
    return propose(conn, q[0], msg["content"], json.loads(msg.get("citations") or "[]"), from_answer_id=answer_id)


def approve(conn, aid: str, by: str = "you") -> dict:
    """You sign it off. Its sources' current versions are recorded; another approved answer to the same question retires."""
    item = get(conn, aid)
    if item is None:
        raise KeyError(aid)
    for other in rows(conn.execute("SELECT id, norm FROM approved_answers WHERE status='approved' AND id<>?", (aid,)).fetchall()):
        if _similar(other["norm"], item["norm"]) >= MATCH:
            conn.execute("UPDATE approved_answers SET status='retired' WHERE id=?", (other["id"],))
    conn.execute("UPDATE approved_answers SET status='approved', approved_by=?, approved_at=?, doc_hashes=? WHERE id=?",
                 (by, now(), json.dumps(_hashes(conn, item["citations"])), aid))
    return get(conn, aid)


def retire(conn, aid: str) -> None:
    conn.execute("UPDATE approved_answers SET status='retired' WHERE id=?", (aid,))


def get(conn, aid: str) -> dict | None:
    item = row(conn.execute("SELECT * FROM approved_answers WHERE id=?", (aid,)).fetchone())
    if item:
        item["citations"], item["doc_hashes"] = json.loads(item["citations"]), json.loads(item["doc_hashes"])
    return item


def listing(conn, status: str | None = None) -> list[dict]:
    q = "SELECT * FROM approved_answers" + (" WHERE status=?" if status else "") + " ORDER BY created_at DESC"
    out = rows(conn.execute(q, (status,) if status else ()).fetchall())
    for item in out:
        item["citations"], item["doc_hashes"] = json.loads(item["citations"]), json.loads(item["doc_hashes"])
        item["stale"] = stale(conn, item) if item["status"] == "approved" else []
    return out


def stale(conn, item: dict) -> list[str]:
    """The cited documents that changed (or went) since you approved: the answer needs your re-check."""
    now_hashes = _hashes(conn, item["citations"])
    return [d for d, h in item["doc_hashes"].items() if now_hashes.get(d) != h]


def match(conn, question: str) -> tuple[dict | None, dict | None]:
    """(approved answer to serve, approved answer that matched but is stale). Best match by shared key terms."""
    norm = _norm(question)
    if not norm:
        return None, None
    try:
        cands = rows(conn.execute("SELECT * FROM approved_answers WHERE status='approved'").fetchall())
    except Exception:  # noqa: BLE001 - a database from before migration 0035
        return None, None
    best = max(((_similar(norm, c["norm"]), c) for c in cands), key=lambda x: x[0], default=(0.0, None))
    if best[0] < MATCH:
        return None, None
    item = get(conn, best[1]["id"])
    return (None, item) if stale(conn, item) else (item, None)
