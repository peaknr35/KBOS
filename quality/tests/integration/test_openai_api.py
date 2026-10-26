"""OpenAI-compatible /v1 endpoint: grounded answers with sources, streaming, auth, read-only."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from kbos.api.app import create_app
from kbos.services import Services
from tests.conftest import make_settings


def make_client(tmp_path, **ov):
    svc = Services(make_settings(tmp_path, **ov), db_path=tmp_path / "k.sqlite")
    return TestClient(create_app(svc)), svc


def test_chat_completion_is_grounded_and_stores_nothing(tmp_path, monkeypatch):
    monkeypatch.delenv("KBOS_API_TOKEN", raising=False)
    c, svc = make_client(tmp_path)
    c.post("/api/knowledge/notes", json={"title": "Atlas decisions", "text": "# Atlas\n\nWe chose Postgres for the ledger in March."})
    r = c.post("/v1/chat/completions", json={"model": "kbos", "messages": [
        {"role": "system", "content": "be brief"},
        {"role": "user", "content": "Which database did we choose for the Atlas ledger? I prefer bullet points."}]})
    assert r.status_code == 200
    body = r.json()
    text = body["choices"][0]["message"]["content"]
    assert body["object"] == "chat.completion" and "[S1]" in text and "Sources:\n[S1] Atlas decisions" in text
    assert svc.db.conn.execute("SELECT COUNT(*) FROM conversations").fetchone()[0] == 0     # not archived
    assert svc.db.conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0] == 0          # nothing remembered


def test_streaming_and_models(tmp_path, monkeypatch):
    monkeypatch.delenv("KBOS_API_TOKEN", raising=False)
    c, _ = make_client(tmp_path)
    ids = [m["id"] for m in c.get("/v1/models").json()["data"]]
    assert ids[0] == "kbos" and "kbos/stub" in ids
    r = c.post("/v1/chat/completions", json={"model": "kbos/stub", "stream": True,
                                             "messages": [{"role": "user", "content": [{"type": "text", "text": "hello"}]}]})
    lines = [l[6:] for l in r.text.splitlines() if l.startswith("data: ")]
    assert lines[-1] == "[DONE]"
    chunks = [json.loads(l) for l in lines[:-1]]
    assert chunks[0]["choices"][0]["delta"] == {"role": "assistant"}
    assert chunks[-1]["choices"][0]["finish_reason"] == "stop"
    assert c.post("/v1/chat/completions", json={"model": "kbos/nope", "messages": [{"role": "user", "content": "x"}]}).status_code == 404


def test_needs_the_api_token(tmp_path, monkeypatch):
    monkeypatch.setenv("KBOS_API_TOKEN", "t0ken")
    c, _ = make_client(tmp_path)
    msg = {"messages": [{"role": "user", "content": "hi"}]}
    assert c.post("/v1/chat/completions", json=msg).status_code == 401
    assert c.post("/v1/chat/completions", json=msg, headers={"Authorization": "Bearer t0ken"}).status_code == 200


def test_not_available_in_public_mode(tmp_path, monkeypatch):
    monkeypatch.delenv("KBOS_API_TOKEN", raising=False)
    c, _ = make_client(tmp_path, server={"mode": "public"})
    assert c.get("/v1/models").status_code == 404
