"""Shared fixtures. No test touches the network or needs a real API key."""

from __future__ import annotations

import json

import httpx
import pytest

import os

from kbos.config import ProviderCfg, Settings
from kbos.services import Services

# Tests must never see the owner's real .env (live keys = real network calls and real bills).
os.environ["KBOS_NO_DOTENV"] = "1"
REAL_SECRETS = ("KBOS_API_TOKEN", "ANTHROPIC_API_KEY", "OPENAI_API_KEY", "MOONSHOT_API_KEY", "GEMINI_API_KEY", "XAI_API_KEY",
                "TYPESAFE_API_KEY", "TAVILY_API_KEY", "BRAVE_API_KEY", "NOTION_TOKEN", "WHATSAPP_TOKEN", "WHATSAPP_APP_SECRET",
                "WHATSAPP_VERIFY_TOKEN", "WHATSAPP_PHONE_NUMBER_ID", "GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_REFRESH_TOKEN",
                "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHANNEL_ID", "KBOS_STORAGE_KEY",
                "GITHUB_TOKEN", "HUBSPOT_TOKEN", "SHOPIFY_STORE", "SHOPIFY_TOKEN", "GMAIL_ADDRESS", "GMAIL_APP_PASSWORD")


@pytest.fixture(autouse=True)
def _no_real_secrets(monkeypatch):
    """Every test starts with no credentials; a test that needs one sets a fake value itself."""
    for name in REAL_SECRETS:
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(autouse=True)
def _every_addon_on(monkeypatch):
    """Settings read from the environment (the CLI, `kbos mcp`) turn every add-on on, so their tests run. The shipped
    default is KBOS Slim Core (M68); test_slim_core.py removes this to check it."""
    monkeypatch.setenv("KBOS_FEATURES__ADDONS", '["all"]')


@pytest.fixture(autouse=True)
def _no_rate_limit_waits(monkeypatch):
    """A mocked 429 retries at once (real use waits seconds between tries)."""
    from kbos.providers import base
    monkeypatch.setattr(base, "RATE_LIMIT_WAITS", (0, 0))


@pytest.fixture(autouse=True)
def _no_real_network(monkeypatch):
    """Belt and braces: any HTTP request without a mock transport fails loudly instead of reaching the internet."""
    import httpx

    def refuse(self, request, *a, **k):
        raise httpx.ConnectError(f"test tried a real network call to {request.url.host}", request=request)

    async def refuse_async(self, request, *a, **k):
        raise httpx.ConnectError(f"test tried a real network call to {request.url.host}", request=request)

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", refuse)
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", refuse_async)


def make_settings(tmp_path, **overrides) -> Settings:
    s = Settings.model_validate({
        "paths": {"data_dir": str(tmp_path / "data")},
        "wiki": {"dir": str(tmp_path / "wiki")},       # never the real vault
        "models": {"default": "stub"},
        "providers": {
            "stub": ProviderCfg(kind="stub", model="stub-1", local=True),
            "openai": ProviderCfg(kind="openai_compat", base_url="https://api.openai.com/v1", api_key_env="OPENAI_API_KEY",
                                  model="gpt-test", prices={"gpt-test": [1.0, 2.0]}),
            "kimi": ProviderCfg(kind="openai_compat", base_url="https://api.moonshot.ai/v1", api_key_env="MOONSHOT_API_KEY", model="kimi-k2.6"),
            "anthropic": ProviderCfg(kind="anthropic", base_url="https://api.anthropic.com", api_key_env="ANTHROPIC_API_KEY", model="claude-test"),
            "ollama": ProviderCfg(kind="openai_compat", base_url="http://ollama:11434/v1", model="llama3.2", local=True),
        },
        "runtime": {"require_spec_approval": False, "lease_seconds": 2},
        "memory": {"auto_accept": True},              # most tests exercise the auto level; the shipped default is gated (M68)
        "features": {"addons": ["all"]},             # every add-on on, so their tests run; the shipped default is Slim Core (M68)
        "web_search": {"backend": "none"},
    })
    for section, values in overrides.items():
        sub = getattr(s, section)
        for k, v in values.items():
            setattr(sub, k, v)
    return s


@pytest.fixture
def settings(tmp_path):
    return make_settings(tmp_path)


@pytest.fixture
def services(settings, tmp_path):
    return Services(settings, db_path=tmp_path / "kbos.sqlite")


def sse_body(events: list[dict]) -> bytes:
    return "".join(f"data: {json.dumps(e)}\n\n" for e in events).encode() + b"data: [DONE]\n\n"


class Recorder:
    """httpx transport that records requests and replies from a handler."""

    def __init__(self, handler):
        self.requests: list[httpx.Request] = []
        self._handler = handler
        self.transport = httpx.MockTransport(self._handle)

    def _handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return self._handler(request)
