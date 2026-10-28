"""Connectors: any MCP server as KBOS tools (tested against a real stdio server, fake_mcp_server.py), gates, sync into
knowledge, and importing Claude's configs without ever copying a secret into settings."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from kbos import connectors as C
from kbos.config import ConnectorCfg
from kbos.connectors.client import ConnectorError

FAKE = str(Path(__file__).with_name("fake_mcp_server.py"))


def crm(**kw) -> ConnectorCfg:
    return ConnectorCfg(name="crm", command=sys.executable, args=[FAKE], env_keys=["FAKE_CRM_TOKEN"], **kw)


@pytest.fixture
def connected(services, monkeypatch):
    monkeypatch.setenv("FAKE_CRM_TOKEN", "t0k3n")
    C.add(services.settings, crm(sync_resources=["crm://"], sync_tools=[{"tool": "open_deals", "title": "Open deals"}]))
    return services


async def test_discovery_registers_tools_with_the_right_approval(connected):
    info = await C.test(connected.settings, "crm")
    assert {t["name"] for t in info["tools"]} == {"open_deals", "whoami", "create_deal"} and info["resources"]
    reg = connected.tools
    reg.refresh_connectors()
    assert reg.tools["crm_open_deals"].requires_approval is False          # read-only hint → runs on its own
    assert reg.tools["crm_create_deal"].requires_approval is True          # changes things → waits for you
    assert reg.check("crm_open_deals", ["connectors"])[0]
    assert reg.check("crm_open_deals", ["crm_*"])[0]
    assert not reg.check("crm_open_deals", ["kb_search"])[0]
    assert "crm_whoami" in reg.describe(["connectors"])


async def test_a_call_returns_evidence_and_env_keys_reach_the_server(connected):
    await C.test(connected.settings, "crm")
    connected.tools.refresh_connectors()
    out = await connected.tools.tools["crm_whoami"].fn(connected, {}, None)
    assert out["evidence"][0]["passage"] == "token=set" and out["evidence"][0]["kind"] == "connector"
    deals = await connected.tools.tools["crm_open_deals"].fn(connected, {"stage": "pilot"}, None)
    assert "Globex" in deals["evidence"][0]["passage"] and "Acme" not in deals["evidence"][0]["passage"]


async def test_a_missing_env_key_is_named_not_leaked(services, monkeypatch):
    monkeypatch.delenv("FAKE_CRM_TOKEN", raising=False)
    C.add(services.settings, crm())
    with pytest.raises(ConnectorError, match="add FAKE_CRM_TOKEN to .env"):
        await C.test(services.settings, "crm")


async def test_approval_all_gates_every_tool(services, monkeypatch):
    monkeypatch.setenv("FAKE_CRM_TOKEN", "x")
    C.add(services.settings, crm(approval="all"))
    await C.test(services.settings, "crm")
    services.tools.refresh_connectors()
    assert all(services.tools.tools[n].requires_approval for n in ("crm_open_deals", "crm_whoami", "crm_create_deal"))


def test_gates_privacy_self_loop_and_desktop(services):
    s = services.settings
    web = ConnectorCfg(name="notion", transport="http", url="https://mcp.example.com/mcp")
    assert C.blocked(s, web) is None
    s.privacy.level = "local"
    assert "privacy" in C.blocked(s, web)
    assert C.blocked(s, crm()) is None                                     # stdio is local
    s.privacy.level = "hybrid"
    for bad in (ConnectorCfg(name="kbos", command="kbos", args=["mcp"]),
                ConnectorCfg(name="me", command=r"E:\x\.venv\Scripts\kbos.exe", args=["mcp"]),
                ConnectorCfg(name="me2", transport="http", url="http://127.0.0.1:8787/mcp")):
        with pytest.raises(ValueError, match="KBOS itself"):
            C.validate(s, bad)
    desk = ConnectorCfg(name="desk", command="desk-mcp", desktop=True)
    assert "full" in C.blocked(s, desk)
    s.computer.access = "full"
    assert C.blocked(s, desk) is None


async def test_desktop_connectors_always_ask(services, monkeypatch):
    monkeypatch.setenv("FAKE_CRM_TOKEN", "x")
    services.settings.computer.access = "full"
    C.add(services.settings, crm(desktop=True))
    await C.test(services.settings, "crm")
    services.tools.refresh_connectors()
    assert services.tools.tools["crm_whoami"].requires_approval        # read-only or not, desktop control asks


async def test_sync_puts_resources_and_tool_results_into_knowledge(connected):
    from kbos.connectors.sync import sync
    await C.test(connected.settings, "crm")
    r = await sync(connected, "crm")
    assert r["resources"] == 1 and r["tools"] == 1 and r["updated"] == 2 and not r["errors"]
    hits = connected.knowledge.search("Globex legal review pipeline")
    assert hits and hits[0].source == "connector:crm" and hits[0].project == "crm"
    again = await sync(connected, "crm")
    assert again["updated"] == 0                                           # unchanged → skipped


async def test_a_write_tool_can_never_be_a_sync_tool(services, monkeypatch):
    from kbos.connectors.sync import sync
    monkeypatch.setenv("FAKE_CRM_TOKEN", "x")
    C.add(services.settings, crm(sync_tools=[{"tool": "create_deal", "args": {"name": "x", "amount": 1}}]))
    await C.test(services.settings, "crm")
    with pytest.raises(ConnectorError, match="changes things"):
        await sync(services, "crm")


def test_import_from_claude_never_copies_a_secret(services, tmp_path, monkeypatch):
    from kbos.connectors import importer
    cfg = tmp_path / "claude.json"
    cfg.write_text(json.dumps({"mcpServers": {
        "kbos": {"type": "stdio", "command": "kbos", "args": ["mcp"]},
        "Linear": {"type": "http", "url": "https://mcp.linear.app/mcp", "headers": {"Authorization": "Bearer lin_secret_123"}},
        "fs": {"type": "stdio", "command": "npx", "args": ["-y", "server-filesystem"], "env": {"FS_TOKEN": "fs_secret_456"}},
        "alphaxiv": {"type": "http", "url": "https://api.alphaxiv.org/mcp/v1"},
    }}), encoding="utf-8")
    env = tmp_path / ".env"
    monkeypatch.setattr(importer, "sources", lambda: [("Claude Code", cfg)])
    monkeypatch.setattr(importer, "ENV_FILE", env)
    monkeypatch.delenv("ALPHAXIV_API_KEY", raising=False)
    rows = {r["name"]: r for r in importer.preview(services.settings)}
    assert rows["kbos"]["status"] == "self" and rows["alphaxiv"]["status"] == "needs token"
    assert rows["linear"]["secrets_in_file"] == ["LINEAR_AUTHORIZATION"] and "lin_secret_123" not in json.dumps(rows)
    added = importer.apply(services.settings)
    assert set(added) == {"linear", "fs", "alphaxiv"}
    stored = (services.settings.data_dir / "connectors.json").read_text(encoding="utf-8")
    assert "secret" not in stored and "${LINEAR_AUTHORIZATION}" in stored and "FS_TOKEN" in stored
    assert not env.exists()                                                # nothing written to .env without --move-secrets
    for n in added:
        C.remove(services.settings, n)
    importer.apply(services.settings, move_secrets=True)
    text = env.read_text(encoding="utf-8")
    assert "LINEAR_AUTHORIZATION=lin_secret_123" in text and "FS_TOKEN=fs_secret_456" in text


def test_import_uses_a_matching_key_already_in_env(services, tmp_path, monkeypatch):
    from kbos.connectors import importer
    cfg = tmp_path / "claude.json"
    cfg.write_text(json.dumps({"mcpServers": {"alphaxiv": {"type": "http", "url": "https://api.alphaxiv.org/mcp/v1"}}}), encoding="utf-8")
    monkeypatch.setattr(importer, "sources", lambda: [("Claude Code", cfg)])
    monkeypatch.setenv("ALPHAXIV_API_KEY", "k")
    row = importer.preview(services.settings)[0]
    assert row["status"] == "ready" and "ALPHAXIV_API_KEY" in row["note"]
