"""Who wrote it: an MCP write is stamped with the calling tool (its clientInfo.name), so the memory history says
"Cursor, through MCP" — and a named tool still can't replace a fact you set (only the label changes, not trust)."""

from __future__ import annotations

import json

from mcp import Client
from mcp.types import Implementation

from kbos.mcp import build_server, harness
from kbos.memory.semantic.origins import origin


def _text(result) -> str:
    return "\n".join(c.text for c in result.content if getattr(c, "text", None))


def _sources(services, needle: str) -> list[str]:
    return [r[0] for r in services.db.conn.execute(
        "SELECT s.source_id FROM memory_sources s JOIN memories m ON m.id=s.memory_id "
        "WHERE m.content LIKE ? AND s.source_type='claude'", (f"%{needle}%",))]


def test_client_names_map_to_stable_labels():
    assert harness("claude-code") == "claude-code"
    assert harness("Cursor") == "cursor"
    assert harness("codex-mcp-client") == "codex"
    assert harness("Visual Studio Code") == "vscode"
    assert harness("claude-ai") == "claude-desktop"
    assert harness("") == harness(None) == harness("my-script") == "other"


async def test_remember_handoff_and_decision_name_the_tool(services):
    async with Client(build_server(services), client_info=Implementation(name="Cursor", version="1")) as c:
        assert "accept" in _text(await c.call_tool("remember", {"text": "The office closes at 5 pm", "kind": "fact"}))
        await c.call_tool("handoff", {"note": "check the Harbor invoices next"})
        await c.call_tool("decide", {"title": "Pick a CRM", "conclusion": "stay on email for now"})
        did = services.db.conn.execute("SELECT id FROM decisions").fetchone()[0]
        await c.call_tool("decide", {"decision_id": did, "outcome": "it worked fine"})
    assert _sources(services, "office closes") == ["mcp:cursor"]
    assert _sources(services, "Harbor invoices") == ["mcp-handoff:cursor"]
    conn = services.db.conn
    dsid = f"decision:{did}@cursor"     # the source an outcome is recorded with (the lesson itself may be held back)
    assert origin(conn, "claude", "mcp:cursor")["label"] == "Cursor, through MCP"
    assert origin(conn, "claude", "mcp-handoff:cursor")["label"] == "Cursor's handoff note, through MCP"
    d = origin(conn, "claude", dsid)
    assert d["label"] == "Cursor recorded a decision, through MCP" and d["link"]["decision_id"] == did
    tools = [json.loads(r[0]) for r in conn.execute("SELECT data FROM events WHERE type='tool' AND message='mcp:remember'")]
    assert tools and tools[0]["client"] == "cursor"


async def test_unnamed_client_still_writes_as_an_ai_tool(services):
    async with Client(build_server(services), client_info=Implementation(name="", version="0")) as c:
        assert "accept" in _text(await c.call_tool("remember", {"text": "Deliveries come on Tuesdays", "kind": "fact"}))
    [sid] = _sources(services, "Deliveries come")
    assert sid == "mcp:other"
    assert origin(services.db.conn, "claude", sid)["label"] == "an AI tool, through MCP"
    assert origin(services.db.conn, "claude", "mcp")["label"] == "an AI tool, through MCP"   # older rows read the same


async def test_named_tool_cannot_replace_your_fact(services):
    """The edge: you set a fact; Cursor's contradicting write waits for you, and the history names Cursor."""
    mine = services.memory.remember("I live in Lisbon", kind="fact")
    async with Client(build_server(services), client_info=Implementation(name="Cursor", version="1")) as c:
        said = _text(await c.call_tool("remember", {"text": "I live in Porto", "kind": "fact"}))
    assert said.startswith("Memory propose"), said
    assert services.memory.get(mine.memory_id)["status"] == "active"
    [q] = [q for q in services.memory.review_queue() if "Porto" in q["content"]]
    assert q["source"]["label"] == "Cursor, through MCP"
