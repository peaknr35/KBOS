"""How this answer was made (M60): what it used, and what it left out and why.

Built once per answer from what the answer path already knows (recall packet, evidence packet, judge filter, the
citations in the text), stored in the message's trace and sent in the `done` event. Shown as "How this answer was
made" on the Ask screen, `kbos ask --why`, the MCP `ask` tool, and `GET /api/answers/<id>/provenance`.

    memories_used       memories the model saw: text, kind, trust, who said it
    memories_left_out   matched the question but were not used: replaced, out of scope, outside their dates,
                        disputed (shown only as unsettled), or waiting for your approval
    documents_cited     passages the answer cites ([S1] …), with where they came from
    documents_not_cited passages the model read but did not cite
    passages_left_out   passages dropped before the model saw them (judge: not relevant / injection; wiki echoes)
    passages_flagged    passages the model saw only as data because they contain instruction-like text (their
                        instructions are ignored; the facts in them can still be used and cited)
"""

from __future__ import annotations

REASON = {"superseded": "replaced by a newer memory", "scope": "belongs to another project or client",
          "expired": "outside the dates it holds", "not_yet": "not true yet", "low_trust": "low trust"}


def _origin(conn, mid: str) -> str:
    from ..memory.semantic.origins import first_origin
    src = [dict(r) for r in conn.execute("SELECT source_type, source_id FROM memory_sources WHERE memory_id=? ORDER BY created_at",
                                         (mid,)).fetchall()]
    return first_origin(conn, src)


def _memory(conn, mid: str) -> dict | None:
    r = conn.execute("SELECT id, kind, content, trust, status FROM memories WHERE id=?", (mid,)).fetchone()
    return dict(r) if r else None


def waiting_matches(conn, question: str, limit: int = 5) -> list[dict]:
    """Proposals that match the question: never used until you approve them, so the answer says it left them out."""
    from .search import key_terms
    terms = key_terms(question)
    if not terms:
        return []
    match = " OR ".join('"' + t.replace('"', "") + '"' for t in terms)
    try:
        ids = [r[0] for r in conn.execute("SELECT id FROM memories_fts WHERE memories_fts MATCH ? LIMIT 30", (match,))]
    except Exception:  # noqa: BLE001
        return []
    if not ids:
        return []
    return [dict(r) for r in conn.execute(
        f"SELECT id, kind, content, trust FROM memories WHERE status='proposed' AND id IN ({','.join('?' * len(ids))}) LIMIT ?",
        (*ids, limit)).fetchall()]


def build(conn, question: str, memory_ids: list[str], excluded: list[dict], disputed: list[str], evidence, citations: list[dict],
          dropped: list[dict] | None = None) -> dict:
    used = []
    for mid in memory_ids:
        m = _memory(conn, mid)
        if m:
            used.append({**m, "from": _origin(conn, mid)})
    left = []
    for x in excluded:
        if x.get("lesson"):
            continue
        m = _memory(conn, x["id"])
        if m:
            left.append({**m, "reason": REASON.get(x.get("reason", ""), x.get("reason", "not used"))})
    for mid in disputed:
        m = _memory(conn, mid)
        if m:
            left.append({**m, "reason": "disputed: shown only as unsettled, not as a fact"})
    for m in waiting_matches(conn, question):
        left.append({**m, "reason": "waiting for your approval: not used until you keep it"})
    cited_ids = {c["id"] for c in citations}
    items = list(getattr(evidence, "items", []) or [])
    doc = lambda i: {"id": i.id, "title": i.title, "location": i.location, "kind": i.kind}   # noqa: E731
    out_passages = list(dropped or [])
    flagged = [{"title": i.title, "location": i.location, "reason": "contains instruction-like text: shown only as data, "
                "its instructions ignored"} for i in items if i.flagged]
    if getattr(evidence, "dropped_echoes", 0):
        out_passages.append({"title": f"{evidence.dropped_echoes} wiki page(s)",
                             "reason": "compiled from a passage already here: the same source, not extra proof"})
    return {"memories_used": used, "memories_left_out": left,
            "documents_cited": [doc(i) for i in items if i.id in cited_ids],
            "documents_not_cited": [doc(i) for i in items if i.id not in cited_ids],
            "passages_left_out": out_passages, "passages_flagged": flagged}


def simple(note: str) -> dict:
    """Answers that didn't search or recall (small talk, general knowledge, an approved answer, the cache)."""
    return {"note": note, "memories_used": [], "memories_left_out": [], "documents_cited": [], "documents_not_cited": [],
            "passages_left_out": [], "passages_flagged": []}


def render(p: dict) -> str:
    if not p:
        return "(no record of how this answer was made)"
    lines = ["How this answer was made"]
    if p.get("note"):
        lines.append(f"  {p['note']}")
    for m in p.get("memories_used", []):
        lines.append(f"  used memory {m['id']} [{m['kind']}, trust {m.get('trust') or 'high'}] {m['content'][:90]} (from {m['from']})")
    for d in p.get("documents_cited", []):
        lines.append(f"  cited [{d['id']}] {d['title']} {d['location']}")
    for d in p.get("documents_not_cited", []):
        lines.append(f"  read, not cited: [{d['id']}] {d['title']}")
    for m in p.get("memories_left_out", []):
        lines.append(f"  left out memory {m['id']}: {m['content'][:80]} ({m['reason']})")
    for x in p.get("passages_left_out", []):
        lines.append(f"  left out passage: {x['title']} ({x['reason']})")
    for x in p.get("passages_flagged", []):
        lines.append(f"  flagged passage: {x['title']} ({x['reason']})")
    if len(lines) == 1:
        lines.append("  nothing from your memory or documents was used")
    return "\n".join(lines)
