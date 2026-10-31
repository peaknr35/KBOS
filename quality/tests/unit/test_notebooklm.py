"""NotebookLM as a connector (M28), against fake_notebooklm_server.py: the preset's allowlist and vouched read-only
tools, the setup steps when the server isn't installed, the notebooks → sources sync, ask, and Studio into the vault."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from kbos import connectors as C
from kbos.config import ConnectorCfg
from kbos.connectors import notebooklm as N
from kbos.connectors.client import ConnectorError
from kbos.connectors.sync import check_sync_tools, sync

FAKE = str(Path(__file__).with_name("fake_notebooklm_server.py"))


@pytest.fixture
async def nlm(services, monkeypatch, tmp_path):
    monkeypatch.setenv("FAKE_NLM_DIR", str(tmp_path / "nlm-downloads"))
    services.settings.notebooklm.pace_s = 0
    services.settings.notebooklm.studio_poll_s = 0
    r = await N.connect(services.settings, sys.executable, [FAKE])
    C.update(services.settings, "notebooklm", env_keys=["FAKE_NLM_DIR"])
    await C.test(services.settings, "notebooklm")
    return services, r


async def test_setup_steps_when_the_server_is_not_installed(services, monkeypatch):
    monkeypatch.setattr(N.shutil, "which", lambda _: None)
    with pytest.raises(ValueError, match="uv tool install notebooklm-mcp-cli") as exc:
        await N.connect(services.settings)
    assert "nlm login" in str(exc.value)
    assert not any(c.name == "notebooklm" for c in C.all_connectors(services.settings))


async def test_allowlist_hides_tools_and_only_vouched_reads_run_alone(nlm):
    services, r = nlm
    assert r["error"] == "" and "WARNING" not in r["warning"] and "Unofficial" in r["warning"]
    reg = services.tools
    reg.refresh_connectors()
    names = {n for n in reg.tools if n.startswith("notebooklm_")}
    assert "notebooklm_notebook_delete" not in names                       # on the server, not in the allowlist
    assert reg.tools["notebooklm_notebook_list"].requires_approval is False  # vouched read-only (server says nothing)
    assert reg.tools["notebooklm_source_get_content"].requires_approval is False
    for asks in ("notebook_query", "studio_create", "download_artifact", "studio_status"):
        assert reg.tools[f"notebooklm_{asks}"].requires_approval is True    # writes history / makes / saves / can rename
    tools = {t["name"]: t for t in C.offered(C.get(services.settings, "notebooklm"), C.cached(services.settings, "notebooklm"))}
    assert tools["notebook_list"]["read_only"] and not tools["notebook_list"]["server_read_only"]


async def test_read_only_override_is_what_lets_a_tool_sync(services):
    from kbos.connectors.client import discover
    fake = str(Path(__file__).with_name("fake_mcp_server.py"))
    C.add(services.settings, ConnectorCfg(name="crm", command=sys.executable, args=[fake], env_keys=[],
                                          sync_tools=[{"tool": "create_deal", "args": {"name": "x", "amount": 1}}]))
    info = await discover(C.get(services.settings, "crm"))
    assert {t["name"] for t in info["tools"]} >= {"create_deal"}
    await C.test(services.settings, "crm")
    assert check_sync_tools(services.settings, "crm") == ["create_deal: changes things, so it can't be a sync tool"]
    C.update(services.settings, "crm", read_only=["create_deal"], tools=["open_deals", "create_deal"])
    assert check_sync_tools(services.settings, "crm") == []
    reg = services.tools
    reg.refresh_connectors()
    assert "crm_whoami" not in reg.tools and "crm_open_deals" in reg.tools          # allowlist


async def test_sync_walks_notebooks_into_knowledge_and_skips_unchanged(nlm):
    services, _ = nlm
    r = await sync(services, "notebooklm")
    assert (r["notebooks"], r["sources"], r["errors"]) == (2, 3, [])
    hits = services.knowledge.search("after-hours calls plumbers")
    assert any(h.title.startswith("Plumbing leads") and h.source == "connector:notebooklm" for h in hits)
    again = await sync(services, "notebooklm")
    assert again["updated"] == 0                                             # same text: nothing rewritten


async def test_sync_respects_the_source_cap(nlm):
    services, _ = nlm
    services.settings.notebooklm.max_sources = 2
    r = await sync(services, "notebooklm")
    assert r["sources"] == 2 and r["skipped"] == 1


async def test_ask_and_a_bad_notebook_name(nlm):
    services, _ = nlm
    r = await N.ask(services.settings, "plumbing", "what is missed?")
    assert r["notebook"] == "Plumbing leads" and "after-hours" in r["answer"]
    with pytest.raises(ConnectorError, match="no notebook matches"):
        await N.ask(services.settings, "gardening", "?")


async def test_studio_report_lands_in_data_and_the_vault(nlm):
    services, _ = nlm
    r = await N.studio(services, "SEO", "report")
    f = Path(r["file"])
    assert f.is_file() and f.parent == services.settings.data_dir / "notebooklm"
    assert "After-hours calls are the gap" in f.read_text(encoding="utf-8")
    page = Path(r["page"])
    assert page.is_file() and page.parent.name == "notebooklm"
    assert services.settings.wiki_dir in page.parents
    with pytest.raises(ConnectorError, match="Studio type is one of"):
        await N.studio(services, "SEO", "poem")
