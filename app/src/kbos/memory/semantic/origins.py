"""Where a memory came from, in words you can check (M60).

Every `memory_sources` row is (source_type, source_id, excerpt). `origin()` turns one into a plain label ("you said it
in a chat on 2026-10-30") and, when the original still exists, a link the dashboard and the CLI can open:

    {"kind": "conversation", "conversation_id": …, "message_id": …}    the chat message it came from
    {"kind": "memory", "memory_id": …}                                  the memory it replaced, contradicts or was edited from
    {"kind": "board", "card_id": …} / {"kind": "run", "run_id": …}      the card or run that wrote it

A source whose original was deleted keeps its excerpt and says so; it never pretends to link.
"""

from __future__ import annotations

USER = {"explicit": "you said it (remember)", "api": "you, through the API", "capture": "you, a captured note",
        "correction": "your correction", "review-edit": "you, edited in the review inbox", "eval": "you (test)"}
TOOL = {"mcp": "an AI tool, through MCP", "mcp-handoff": "an AI tool's handoff note, through MCP"}
IMPORTED = {"whatsapp": "a WhatsApp message", "kbos": "KBOS itself", "handoff": "your end-of-day handoff",
            "lesson": "a lesson from a run", "heldout": "a test wording"}


def _message(conn, mid: str) -> dict | None:
    try:
        r = conn.execute("SELECT conversation_id, role, created_at FROM messages WHERE id=?", (mid,)).fetchone()
    except Exception:  # noqa: BLE001
        return None
    return {"conversation_id": r[0], "role": r[1], "at": r[2][:10]} if r else None


def origin(conn, source_type: str, source_id: str) -> dict:
    sid = source_id or "-"
    if source_type == "user":
        return {"label": USER.get(sid, f"you ({sid})"), "link": None}
    if source_type in ("message", "correction"):
        if sid.startswith("perplexity:"):
            return {"label": "imported from Perplexity", "link": None}
        m = _message(conn, sid)
        what = "you said it in a chat" if source_type == "message" else "your correction of an answer"
        if m is None:
            return {"label": f"{what} (that message is no longer stored)", "link": None}
        return {"label": f"{what} on {m['at']}",
                "link": {"kind": "conversation", "conversation_id": m["conversation_id"], "message_id": sid}}
    if source_type == "claude":
        if sid.startswith("decision:"):
            return {"label": "an AI tool recorded a decision, through MCP", "link": {"kind": "decision", "decision_id": sid[9:]}}
        return {"label": TOOL.get(sid, "an AI tool, through MCP"), "link": None}
    if source_type == "memory":
        return {"label": "replaces, or was edited from, an earlier memory", "link": {"kind": "memory", "memory_id": sid}}
    if source_type == "conflicts_with":
        return {"label": "contradicts another memory", "link": {"kind": "memory", "memory_id": sid}}
    if source_type == "board":
        return {"label": f"a board card ({sid})", "link": {"kind": "board", "card_id": sid}}
    if source_type == "lesson":
        return {"label": f"a lesson from run {sid}", "link": {"kind": "run", "run_id": sid}}
    return {"label": f"imported: {IMPORTED.get(source_type, source_type)}", "link": None}


def with_origins(conn, sources: list[dict]) -> list[dict]:
    return [{**s, **origin(conn, s["source_type"], s["source_id"])} for s in sources]


def first_origin(conn, sources: list[dict]) -> str:
    """The short "from …" for one-line listings (MCP recall, CLI): the first source that isn't a link between memories."""
    for s in sources:
        if s["source_type"] not in ("conflicts_with", "memory"):
            return origin(conn, s["source_type"], s["source_id"])["label"]
    return "no source"
