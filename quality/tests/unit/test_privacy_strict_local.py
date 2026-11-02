"""Pre-sale gate 3 (M68): privacy "local" is strictly local. With nothing in [privacy] local_allow, Telegram, WhatsApp,
Calendar, Google, NotebookLM, the update check, model downloads and a remote sandbox all send nothing."""

import asyncio
import os

import pytest

from kbos import notify
from kbos.integrations import google, whatsapp
from kbos.privacy import OUTBOUND, leaves_machine, outbound


@pytest.fixture
def local(services, monkeypatch):
    s = services.settings
    s.privacy.level, s.privacy.local_allow = "local", []
    s.integrations.whatsapp_enabled = True
    s.calendar.google_enabled = True
    s.calendar.ics_feeds = ["https://calendar.example.com/feed.ics"]
    s.updates.check = True
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:fake")
    monkeypatch.setenv("TELEGRAM_CHANNEL_ID", "-100123")
    sent = []

    def record(*a, **k):
        sent.append((a, k))
        raise AssertionError("tried to send off this computer under privacy local")
    monkeypatch.setattr("httpx.AsyncClient.send", record)
    monkeypatch.setattr("httpx.Client.send", record)
    services.sent = sent
    return services


def test_every_outbound_connection_is_named_and_off(local):
    for name in OUTBOUND:
        assert outbound(local.settings, name), name
    assert leaves_machine(local.settings) == []


def test_telegram_whatsapp_and_calendar_send_nothing(local):
    from kbos.tools.calendar import list_events
    assert not notify.enabled(local.settings)
    asyncio.run(whatsapp.send_text(local, "+10000000000", "hi"))       # refused before any request is built
    assert asyncio.run(whatsapp.handle_webhook(local, b"{}", None)) == 404
    assert isinstance(asyncio.run(list_events(local)), list)          # local events only, no feed, no Google
    with pytest.raises(google.GoogleNotConfigured, match="local"):
        asyncio.run(google.access_token(local))
    assert local.sent == []


def test_google_sign_in_is_refused(local):
    with pytest.raises(SystemExit, match="local"):
        google.authorize(local.settings, "scope", "Calendar")


def test_the_update_check_asks_nobody(local, monkeypatch):
    from kbos.api import routes_teams
    called = []
    monkeypatch.setattr("kbos.cli.update.check", lambda **k: called.append(k) or {"latest": "9", "update_available": True})
    routes_teams._latest(local)
    assert called == []


def test_notebooklm_counts_as_a_network_connector():
    from kbos.connectors.notebooklm import preset
    assert preset("notebooklm-mcp").local is False


def test_a_remote_sandbox_is_refused_but_a_local_one_is_not(local):
    from kbos.tools.sandbox import SandboxUnavailable, run_code
    local.settings.sandbox.url = "https://sandbox.example.com"
    with pytest.raises(SandboxUnavailable, match="another machine"):
        asyncio.run(run_code(local, "print(1)"))
    local.settings.sandbox.url = "http://127.0.0.1:9"
    with pytest.raises(Exception) as exc:             # allowed through the gate; nothing listens there in tests
        asyncio.run(run_code(local, "print(1)"))
    assert "another machine" not in str(exc.value)


def test_model_downloads_go_offline(local, monkeypatch):
    from kbos.voice import speech
    monkeypatch.delenv("HF_HUB_OFFLINE", raising=False)
    speech._no_downloads(local)
    assert os.environ.get("HF_HUB_OFFLINE") == "1"
    monkeypatch.delenv("HF_HUB_OFFLINE")


def test_the_shipped_template_allows_nothing_under_local():
    import tomllib
    from pathlib import Path
    root = Path(__file__).resolve().parents[3]
    t = tomllib.loads((root / "factory/config/settings.example.toml").read_text(encoding="utf-8"))
    assert t["privacy"].get("local_allow", []) == []
