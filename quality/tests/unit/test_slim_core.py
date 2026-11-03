"""KBOS Slim Core (M68, features.py): a default install loads only the core. Crew, council, board, loop, wiki, voice,
the brain gauges, the code graph, Context Lab, WhatsApp and Telegram are add-ons, off until named in [features] addons."""

import asyncio

import pytest
from fastapi.testclient import TestClient

from kbos import features
from kbos.api.app import create_app
from kbos.config import FeaturesCfg, Settings, get_settings
from kbos.services import Services
from tests.conftest import make_settings


@pytest.fixture
def slim(tmp_path):
    s = make_settings(tmp_path)
    s.features = FeaturesCfg()                 # the shipped default: no add-ons
    return Services(s, db_path=tmp_path / "kbos.sqlite")


def test_the_shipped_default_has_no_addons():
    assert Settings().features.addons == []
    assert features.enabled(Settings()) == []


@pytest.mark.parametrize("path", ["/api/wiki", "/api/runs", "/api/council/roster", "/api/board", "/api/voice",
                                  "/api/brain", "/api/brains", "/api/contextlab/suites", "/api/teams", "/api/loops"])
def test_addon_routes_are_gone(slim, path):
    assert TestClient(create_app(slim)).get(path).status_code in (404, 405)


@pytest.mark.parametrize("path", ["/api/memory/review", "/api/memory/still-true", "/api/memory/export",
                                  "/api/knowledge", "/api/conversations", "/api/claims", "/api/memory/health", "/api/config"])
def test_core_routes_stay(slim, path):
    assert TestClient(create_app(slim)).get(path).status_code == 200


def test_config_tells_the_dashboard_what_is_on(slim):
    c = TestClient(create_app(slim)).get("/api/config").json()
    assert c["addons"] == []
    slim.settings.features.addons = ["wiki"]
    assert TestClient(create_app(slim)).get("/api/config").json()["addons"] == ["wiki"]
    assert TestClient(create_app(slim)).get("/api/wiki").status_code == 200


def test_mcp_lists_core_tools_only(slim):
    from mcp import Client

    from kbos.mcp import build_server

    async def names():
        async with Client(build_server(slim)) as c:
            return {t.name for t in (await c.list_tools()).tools}
    got = asyncio.run(names())
    assert {"recall", "remember", "memory_review", "search_knowledge", "ask"} <= got
    assert not got & {"dispatch", "council", "board", "wiki_page", "graph_ask", "brain_state", "context_lab", "loop"}


def test_addon_cli_commands_are_hidden_and_explain_themselves(monkeypatch, capsys):
    from kbos.cli import main as cli
    monkeypatch.delenv("KBOS_FEATURES__ADDONS", raising=False)
    get_settings.cache_clear()
    try:
        with pytest.raises(SystemExit) as out:
            cli.main(["--help"])
        shown = capsys.readouterr().out
        assert "recall" in shown and "memory" in shown
        for cmd in ("dispatch", "council", "wiki", "voice", "graphify", "contextlab", "board"):
            assert f",{cmd}," not in shown and f"{{{cmd}," not in shown
        with pytest.raises(SystemExit) as out:
            cli.main(["voice", "status"])
        assert "add-on" in str(out.value) and '[features] addons = ["voice"]' in str(out.value)
    finally:
        get_settings.cache_clear()


def test_addon_loops_do_not_start(slim, monkeypatch):
    started = []
    import kbos.brains.reflect as reflect
    import kbos.notify as notify
    import kbos.runtime.teams as teams
    import kbos.runtime.worker as worker

    async def fake(name):
        started.append(name)

    monkeypatch.setattr(worker, "worker_main", lambda svc: fake("worker"))
    monkeypatch.setattr(teams, "team_loop", lambda svc: fake("teams"))
    monkeypatch.setattr(notify, "notify_loop", lambda svc: fake("notify"))
    monkeypatch.setattr(reflect, "reflect_loop", lambda svc: fake("reflect"))
    with TestClient(create_app(slim, embed_worker=True)):
        pass
    assert started == []


def test_every_addon_has_a_reason_and_a_message():
    for name, a in features.ADDONS.items():
        assert a["what"] and set(a) == {"what", "api", "cli", "mcp", "web"}
        assert features.FROZEN_UNTIL in features.message(name)
