"""The phone (M33): quick capture into notes or memory, the share target, and a pairing QR with no token in it."""

from __future__ import annotations

from fastapi.testclient import TestClient

from kbos.api.app import create_app
from kbos.services import Services
from tests.conftest import make_settings


def make_client(tmp_path, **ov):
    svc = Services(make_settings(tmp_path, **ov), db_path=tmp_path / "k.sqlite")
    return TestClient(create_app(svc)), svc


def test_capture_files_a_note_or_a_memory(tmp_path, monkeypatch):
    monkeypatch.delenv("KBOS_API_TOKEN", raising=False)
    c, svc = make_client(tmp_path)
    r = c.post("/api/pocket/capture", json={"text": "Call the tiler about the bathroom quote", "url": "https://example.com/quote"}).json()
    assert r["saved_as"] == "note"
    assert any(h.title.startswith("Captured: Call the tiler") for h in svc.knowledge.search("tiler bathroom quote"))
    m = c.post("/api/pocket/capture", json={"text": "Remember that the van is booked for its MOT on 12 November"}).json()
    assert m["saved_as"] == "memory" and m["memory_id"]
    assert c.post("/api/pocket/capture", json={"text": "  "}).status_code == 400
    assert c.post("/api/pocket/capture", json={"url": "ftp://nope"}).status_code == 400


def test_share_target_saves_and_returns_to_pocket(tmp_path, monkeypatch):
    monkeypatch.delenv("KBOS_API_TOKEN", raising=False)
    c, svc = make_client(tmp_path)
    r = c.post("/pocket/share", data={"title": "Grout guide", "text": "How to regrout tiles https://example.com/g",
                                      "url": "https://example.com/g"}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/pocket?captured=note"
    assert c.post("/pocket/share", data={}, follow_redirects=False).headers["location"] == "/pocket?captured=nothing"


def test_pairing_qr_holds_the_address_and_no_token(tmp_path, monkeypatch):
    monkeypatch.setenv("KBOS_API_TOKEN", "test-token-not-real")
    c, svc = make_client(tmp_path)
    auth = {"Authorization": "Bearer test-token-not-real"}
    assert c.get("/api/pocket/pair", headers=auth).status_code == 404          # phone door off
    svc.settings.remote.trust_tailnet, svc.settings.remote.tailnet_host = True, "kbos-pc.tail1234.ts.net"
    r = c.get("/api/pocket/pair", headers=auth).json()
    assert r["url"] == "https://kbos-pc.tail1234.ts.net/pocket"
    assert len(r["cells"]) >= 21 and set("".join(r["cells"])) <= {"0", "1"}      # data the dashboard draws, never markup
    assert "token" not in r["url"]
