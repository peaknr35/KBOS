"""Answer cache: the same question again, with nothing changed, is answered instantly and for $0.

The key folds in everything the answer depended on: the question (normalized), your library's version, your memory
and the active claims release, the model, and the assistant profile. So any ingest, new memory, claims release or
profile change is a miss: entries invalidate themselves instead of going stale. Only fresh questions (no conversation)
whose answer cited your notes are stored; web answers are not (they go stale on their own). TTL: [cache] answers_ttl_s."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from datetime import datetime, timedelta, timezone

from ..storage import now


def _norm(question: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", question.lower())).strip()


def state_version(conn) -> str:
    """What answers depend on, in one cheap string: library, memory and the active claims release."""
    docs = conn.execute("SELECT COUNT(*), MAX(ingested_at) FROM documents").fetchone()
    mem = conn.execute("SELECT COUNT(*), MAX(updated_at) FROM memories").fetchone()
    try:
        rel = conn.execute("SELECT MAX(version) FROM releases WHERE active=1").fetchone()[0]
    except sqlite3.OperationalError:
        rel = None
    try:                          # the chat follows your lessons (M29): a new, edited or retired one changes the answer
        les = conn.execute("SELECT COUNT(*), MAX(COALESCE(reviewed_at, created_at)) FROM lessons WHERE status='active' "
                           "AND kind='lesson' AND scope IN ('all','role:chat')").fetchone()
    except sqlite3.OperationalError:
        les = (None, None)
    return f"{docs[0]}|{docs[1]}|{mem[0]}|{mem[1]}|{rel}|{les[0]}|{les[1]}"


def key(settings, conn, question: str, provider: str, model: str) -> str:
    raw = "|".join([_norm(question), state_version(conn), provider or "", model or "", settings.assistant.model_dump_json(),
                    settings.privacy.mask_pii])
    return hashlib.sha256(raw.encode()).hexdigest()


def get(conn, k: str) -> dict | None:
    try:
        r = conn.execute("SELECT answer, citations, provider, model, created_at FROM answer_cache WHERE key=? AND expires_at > ?",
                         (k, now())).fetchone()
    except sqlite3.OperationalError:          # database before migration 0016
        return None
    if not r:
        return None
    conn.execute("UPDATE answer_cache SET hits=hits+1 WHERE key=?", (k,))
    return {"answer": r[0], "citations": json.loads(r[1]), "provider": r[2], "model": r[3], "created_at": r[4]}


def put(conn, k: str, question: str, answer: str, citations: list[dict], provider: str, model: str, ttl_s: int) -> None:
    exp = (datetime.now(timezone.utc) + timedelta(seconds=ttl_s)).isoformat(timespec="seconds")
    try:
        conn.execute("DELETE FROM answer_cache WHERE expires_at <= ?", (now(),))
        conn.execute("INSERT OR REPLACE INTO answer_cache (key, question, answer, citations, provider, model, hits, created_at, expires_at) "
                     "VALUES (?,?,?,?,?,?,0,?,?)", (k, question[:2000], answer, json.dumps(citations, default=str), provider, model, now(), exp))
    except sqlite3.OperationalError:
        pass


def purge(conn) -> int:
    """Drop expired entries (kbos maintenance)."""
    try:
        return conn.execute("DELETE FROM answer_cache WHERE expires_at <= ?", (now(),)).rowcount
    except sqlite3.OperationalError:
        return 0


def clear(conn) -> int:
    return conn.execute("DELETE FROM answer_cache").rowcount


def stats(conn, hours: int = 24) -> dict:
    """Cache hits vs model-answered questions, and the router's share, from the usage events."""
    since = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat(timespec="seconds")
    hits = answered = cheap = 0
    for (data,) in conn.execute("SELECT data FROM events WHERE type='usage' AND created_at >= ? AND data LIKE '%\"persona\": \"chat\"%'", (since,)):
        d = json.loads(data or "{}")
        if d.get("cached"):
            hits += 1
        else:
            answered += 1
            cheap += bool((d.get("route") or {}).get("cheap"))
    total = hits + answered
    return {"questions": total, "cache_hits": hits, "cache_hit_rate": round(hits / total, 3) if total else 0.0,
            "cheap_share": round(cheap / answered, 3) if answered else 0.0}
