"""M27: the phone door — only the owner's Tailscale login, only on the remote port, only for the tailnet name."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from kbos.api.app import create_app
from kbos.cli.remote import save_remote
from kbos.services import Services
from tests.conftest import make_settings

HOST = "my-pc.tail1234.ts.net"
ME = "owner@example.com"


def _client(tmp_path, monkeypatch, remote_port: int):
    monkeypatch.setenv("KBOS_API_TOKEN", "test-token-not-real")
    s = make_settings(tmp_path, remote={"trust_tailnet": True, "tailnet_host": HOST, "owner_login": ME, "port": remote_port})
    return TestClient(create_app(Services(s, db_path=tmp_path / "k.sqlite")))


def test_owner_login_on_the_remote_port(tmp_path, monkeypatch):
    c = _client(tmp_path, monkeypatch, remote_port=80)                 # TestClient's "server" port is 80
    ok = {"host": HOST, "tailscale-user-login": ME}
    assert c.get("/api/inbox", headers=ok).status_code == 200
    assert c.get("/api/inbox", headers={**ok, "tailscale-user-login": "someone@else.com"}).status_code == 401
    assert c.get("/api/inbox", headers={"host": HOST}).status_code == 401
    assert c.get("/api/inbox", headers={**ok, "host": "evil.example.com"}).status_code == 400   # host check
    # even the real token doesn't open the tailnet door for another login: it's identity-only there
    assert c.get("/api/inbox", headers={"host": HOST, "authorization": "Bearer test-token-not-real"}).status_code == 401


def test_main_port_is_unchanged(tmp_path, monkeypatch):
    c = _client(tmp_path, monkeypatch, remote_port=8789)               # requests arrive on 80: the main port
    forged = {"host": "localhost", "tailscale-user-login": ME}
    assert c.get("/api/inbox", headers=forged).status_code == 401      # a header alone means nothing here
    assert c.get("/api/inbox", headers={"authorization": "Bearer test-token-not-real"}).status_code == 200
    assert c.get("/api/inbox", headers={"host": HOST, "tailscale-user-login": ME,
                                        "authorization": "Bearer test-token-not-real"}).status_code == 400


def test_off_unless_turned_on(tmp_path, monkeypatch):
    monkeypatch.setenv("KBOS_API_TOKEN", "test-token-not-real")
    s = make_settings(tmp_path, remote={"trust_tailnet": False, "tailnet_host": HOST, "owner_login": ME, "port": 80})
    c = TestClient(create_app(Services(s, db_path=tmp_path / "k.sqlite")))
    assert c.get("/api/inbox", headers={"host": "localhost", "tailscale-user-login": ME}).status_code == 401


@pytest.mark.parametrize("start", ["", "[server]\nport = 8787\n", "[remote]\ntrust_tailnet = false\nport = 8789\n\n[x]\ny = 1\n"])
def test_save_remote_settings(tmp_path, start):
    import tomllib
    f = tmp_path / "settings.toml"
    f.write_text(start, encoding="utf-8")
    save_remote(f, {"trust_tailnet": True, "tailnet_host": HOST, "owner_login": ME, "port": 8789})
    data = tomllib.loads(f.read_text(encoding="utf-8"))
    assert data["remote"] == {"trust_tailnet": True, "tailnet_host": HOST, "owner_login": ME, "port": 8789}
    if "[x]" in start:
        assert data["x"] == {"y": 1}
