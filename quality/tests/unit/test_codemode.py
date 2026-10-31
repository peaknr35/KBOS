"""M51: code mode — find tools by need, script tool calls in the sandbox through a guarded gateway."""

from __future__ import annotations

import asyncio
import re
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from kbos.runtime.personas import get_persona
from kbos.tools import Tool
from kbos.tools import codemode as CM


def _ctx(services, allowed):
    persona = get_persona(None, "researcher")
    persona = SimpleNamespace(**{**persona.__dict__, "allowed_tools": allowed})
    return SimpleNamespace(svc=services, run={"id": None}, task={"id": "t1", "role": "researcher"}, persona=persona, role="researcher")


async def _fake(svc, args, ctx):
    return {"summary": "rows", "content": "a,b,c", "evidence": [{"kind": "sheet", "title": "Budget", "location": "sheet:1", "passage": "x"}]}


def _add_connector_tools(services):
    services.tools.add(Tool("sheets_read_range", "read a range of cells from a google sheet", {"range": "A1:B2"}, _fake))
    services.tools.tools["sheets_read_range"].connector = "sheets"
    services.tools.add(Tool("slack_post", "post a message to a slack channel", {"text": "message"}, _fake, requires_approval=True))
    services.tools.tools["slack_post"].connector = "slack"
    services.tools.refresh_connectors = lambda: None            # keep the test's tools (no real connectors here)


def test_find_tools_returns_the_matching_signatures(services):
    _add_connector_tools(services)
    lines = CM.find(services, "read a google sheet", ["kb_search", "connectors"])
    assert lines and lines[0].startswith("- sheets_read_range(range: A1:B2)")
    assert not CM.find(services, "read a google sheet", ["kb_search"])                  # not allowed → not offered


def test_agents_with_a_catalog_get_find_tools_not_the_catalog(services):
    from kbos.context.compiler import compile_context
    from kbos.runtime import scheduler
    from kbos.runtime.ctx import TaskCtx
    _add_connector_tools(services)
    run = scheduler.create_run(services, "x goal here")
    persona = get_persona(None, "researcher")
    persona.allowed_tools = list(persona.allowed_tools) + ["connectors"]
    ctx = TaskCtx(svc=services, run=run, task={"id": "t1", "role": "researcher", "input": {}}, persona=persona, provider_name="stub")
    system, _, manifest = compile_context(ctx, "task", "shape", "")
    assert "- find_tools(" in system and "sheets_read_range" not in system and "find_tools" in manifest["allowed_tools"]


def _client(services):
    from kbos.api.app import create_app
    return TestClient(create_app(services, embed_worker=False))


def test_the_gateway_runs_allowed_tools_and_refuses_the_rest(services):
    _add_connector_tools(services)
    token = CM._open_session(services, _ctx(services, ["kb_search", "connectors"]))
    c = _client(services)
    r = c.post("/api/tool-gateway/call", json={"token": token, "tool": "sheets_read_range", "args": {"range": "A1"}})
    assert r.status_code == 200 and r.json()["content"] == "a,b,c" and r.json()["evidence"][0]["title"] == "Budget"
    assert c.post("/api/tool-gateway/call", json={"token": token, "tool": "slack_post", "args": {}}).status_code == 403   # approval
    assert c.post("/api/tool-gateway/call", json={"token": token, "tool": "run_code", "args": {}}).status_code == 403    # not allowed
    assert c.post("/api/tool-gateway/call", json={"token": "x" * 32, "tool": "kb_search", "args": {}}).status_code == 401
    services.db.conn.execute("UPDATE tool_sessions SET calls = ?", (CM.MAX_CALLS,))
    assert c.post("/api/tool-gateway/call", json={"token": token, "tool": "kb_search", "args": {"query": "x"}}).status_code == 429
    services.db.conn.execute("UPDATE tool_sessions SET calls = 0, expires_at = '2000-01-01T00:00:00+00:00'")
    assert c.post("/api/tool-gateway/call", json={"token": token, "tool": "kb_search", "args": {"query": "x"}}).status_code == 401


def test_a_script_returns_only_what_it_prints_plus_evidence(services, monkeypatch):
    _add_connector_tools(services)
    services.settings.sandbox.url, services.settings.sandbox.gateway_url = "http://sandbox:8790", "http://api:8787"

    async def fake_sandbox(svc, code, timeout=10):              # the sandbox: run the script's calls through the gateway
        compile(code, "main.py", "exec")                        # the prelude + script is valid Python
        token = re.search(r"kbos = _KBOS\('[^']+', '([^']+)'\)", code).group(1)
        for _ in range(2):
            await CM.gateway_call(svc, token, "sheets_read_range", {"range": "A1"})
        return {"exit_code": 0, "stdout": "total: 2 rows\n", "stderr": "", "timed_out": False}
    monkeypatch.setattr("kbos.tools.sandbox.run_code", fake_sandbox)
    out = asyncio.run(CM.run_tool_script(services, {"code": "r = kbos.sheets_read_range(range='A1')\nprint('total')"},
                                         _ctx(services, ["run_code", "connectors"])))
    assert out["content"].strip() == "total: 2 rows" and len(out["evidence"]) == 2 and "2 tool call" in out["summary"]
    assert services.db.conn.execute("SELECT COUNT(*) FROM tool_sessions").fetchone()[0] == 0     # session closed


def test_without_the_sandbox_code_mode_says_so(services):
    with pytest.raises(ValueError, match="needs the sandbox"):
        asyncio.run(CM.run_tool_script(services, {"code": "print(1)"}, _ctx(services, ["run_code"])))
