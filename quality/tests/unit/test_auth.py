"""Auth flow: personal token, localhost exemption, startup refusal, public BYOK, key redaction."""

from __future__ import annotations

import logging

import pytest
from fastapi.testclient import TestClient

from kbos.api.app import create_app
from kbos.logging_setup import RedactingFilter, redact
from kbos.services import Services
from tests.conftest import make_settings


def client(tmp_path, **overrides) -> TestClient:
    s = make_settings(tmp_path, **overrides)
    return TestClient(create_app(Services(s, db_path=tmp_path / "kbos.sqlite")))


def test_healthz_needs_no_auth(tmp_path, monkeypatch):
    monkeypatch.setenv("KBOS_API_TOKEN", "secret-token-1")
    r = client(tmp_path).get("/healthz")
    assert r.status_code == 200 and r.json()["ok"] is True


def test_personal_mode_requires_token_when_set(tmp_path, monkeypatch):
    monkeypatch.setenv("KBOS_API_TOKEN", "secret-token-1")
    c = client(tmp_path)
    assert c.get("/api/config").status_code == 401
    assert c.get("/api/config", headers={"Authorization": "Bearer wrong"}).status_code == 401
    ok = c.get("/api/config", headers={"Authorization": "Bearer secret-token-1"})
    assert ok.status_code == 200 and ok.json()["mode"] == "personal"


def test_localhost_without_token_is_allowed(tmp_path, monkeypatch):
    monkeypatch.delenv("KBOS_API_TOKEN", raising=False)
    assert client(tmp_path).get("/api/config").status_code == 200


def test_refuses_to_start_exposed_without_token(tmp_path, monkeypatch):
    monkeypatch.delenv("KBOS_API_TOKEN", raising=False)
    with pytest.raises(RuntimeError, match="KBOS_API_TOKEN"):
        client(tmp_path, server={"host": "0.0.0.0"})


def test_refuses_a_tunnel_domain_without_token(tmp_path, monkeypatch):
    """A tunnel forwards to 127.0.0.1: localhost binding alone doesn't keep the brain private."""
    monkeypatch.delenv("KBOS_API_TOKEN", raising=False)
    for hosts in (["kbos.example.com"], ["*"]):
        with pytest.raises(RuntimeError, match="allowed_hosts"):
            client(tmp_path, server={"allowed_hosts": hosts})
    assert client(tmp_path, server={"allowed_hosts": ["localhost", "app.localhost"]}).get("/api/config").status_code == 200
    monkeypatch.setenv("KBOS_API_TOKEN", "t")
    client(tmp_path, server={"allowed_hosts": ["kbos.example.com"]})            # with a token it starts


def test_public_mode_has_no_token_and_hides_server_keys(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-server-secret-aaaaaaaaaaaa")
    c = client(tmp_path, server={"mode": "public", "host": "0.0.0.0"})
    cfg = c.get("/api/config").json()
    openai = next(p for p in cfg["providers"] if p["name"] == "openai")
    assert cfg["mode"] == "public" and openai["configured"] is False
    assert "sk-server-secret" not in c.get("/api/config").text


def test_redaction_masks_keys():
    assert "sk-ant" not in redact("calling with sk-ant-api03-abcdefghijklmnop")
    assert redact("Authorization: Bearer abcdefghijklmnopqrstuv") == "Authorization: Bearer [REDACTED]"
    rec = logging.LogRecord("x", logging.INFO, "", 0, "key=%s", ("sk-proj-aaaaaaaaaaaaaaaaaaaaaa",), None)
    RedactingFilter().filter(rec)
    assert "aaaaaaaa" not in rec.getMessage()
