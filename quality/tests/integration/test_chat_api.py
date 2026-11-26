"""End-to-end chat over HTTP with the stub provider: citations, abstention, archive, memory."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from kbos.api.app import create_app
from kbos.services import Services
from tests.conftest import make_settings


def parse_sse(text: str) -> list[dict]:
    out = []
    for block in text.strip().split("\n\n"):
        data = [l[5:].strip() for l in block.splitlines() if l.startswith("data:")]
        if data:
            out.append(json.loads(data[0]))
    return out


def make_client(tmp_path, **ov):
    svc = Services(make_settings(tmp_path, **ov), db_path=tmp_path / "k.sqlite")
    return TestClient(create_app(svc)), svc


def test_chat_cites_notes_and_archives(tmp_path, monkeypatch):
    monkeypatch.delenv("KBOS_API_TOKEN", raising=False)
    c, svc = make_client(tmp_path)
    c.post("/api/knowledge/notes", json={"title": "Atlas decisions", "text": "# Atlas\n\nWe chose Postgres for the ledger in March."})
    r = c.post("/api/chat", json={"message": "Which database did we choose for the Atlas ledger? I prefer short answers in bullet points."})
    events = parse_sse(r.text)
    types = [e["type"] for e in events]
    assert types[0] == "status" and "sources" in types and types[-1] == "done"
    done = events[-1]
    assert done["citations"] and done["citations"][0]["title"] == "Atlas decisions"
    assert "[S1]" in done["answer"]
    assert any(m["kind"] == "preference" for m in done["memory"])   # learned from the message
    conv = c.get(f"/api/conversations/{done['conversation_id']}").json()
    assert [m["role"] for m in conv["messages"]] == ["user", "assistant"]


def test_chat_reports_context_ledger_and_logs_usage(tmp_path, monkeypatch):
    """Every answer says where its prompt tokens went and how much evidence was sent but never cited."""
    monkeypatch.delenv("KBOS_API_TOKEN", raising=False)
    c, svc = make_client(tmp_path)
    for i in range(3):
        c.post("/api/knowledge/notes", json={"title": f"Ledger note {i}", "text": f"# Ledger {i}\n\nThe ledger database is Postgres, note {i}."})
    done = parse_sse(c.post("/api/chat", json={"message": "What database does the ledger use?"}).text)[-1]
    ctx = done["context"]
    assert set(ctx["parts"]) == {"instructions", "memory", "evidence", "history", "question"}
    assert ctx["evidence_sent"] == 3 and ctx["evidence_cited"] == 1      # stub cites only [S1]
    assert ctx["evidence_unused_tokens"] > 0 and 0 < ctx["efficiency"] < 1
    usage = [e for e in svc.events.since("_system") if e["type"] == "usage"]
    assert usage and usage[0]["data"]["context"]["evidence_sent"] == 3   # feeds the brain's ledger + metabolism
    brain = c.get("/api/brain").json()
    assert brain["model_calls_24h"] == 1 and brain["context_waste_24h"] == ctx["evidence_unused_tokens"]


def test_chat_abstains_without_evidence(tmp_path, monkeypatch):
    monkeypatch.delenv("KBOS_API_TOKEN", raising=False)
    c, _ = make_client(tmp_path)
    done = parse_sse(c.post("/api/chat", json={"message": "What is my passport number?"}).text)[-1]
    assert done["abstained"] and "don't have enough information" in done["answer"]


def test_public_mode_chat_stores_nothing(tmp_path):
    c, svc = make_client(tmp_path, server={"mode": "public"})
    done = parse_sse(c.post("/api/chat", json={"message": "hello there friend"}).text)[-1]
    assert done["type"] == "done" and done["conversation_id"] is None
    assert c.get("/api/memory").status_code == 404
    assert c.get("/api/knowledge").status_code == 404


def test_validation_rejects_empty_message(tmp_path, monkeypatch):
    monkeypatch.delenv("KBOS_API_TOKEN", raising=False)
    c, _ = make_client(tmp_path)
    assert c.post("/api/chat", json={"message": ""}).status_code == 422


def test_other_requests_are_answered_while_a_chat_is_still_searching(tmp_path, monkeypatch):
    """Retrieval runs off the event loop: with the embedder stuck mid-question, /healthz on the same loop still answers."""
    import asyncio
    import threading

    import httpx
    import numpy as np

    from kbos.providers import embeddings as E

    monkeypatch.delenv("KBOS_API_TOKEN", raising=False)
    E._INDEX.clear()
    svc = Services(make_settings(tmp_path), db_path=tmp_path / "k.sqlite")

    class StuckEmbedder:
        available, key = True, "fake/stuck@4"
        entered, release = threading.Event(), threading.Event()
        gave_up = False

        def embed_one(self, text):
            self.entered.set()
            self.gave_up = not self.release.wait(10)      # held until /healthz has answered (or 10 s: the loop was blocked)
            return np.asarray([1, 0, 0, 0], dtype=np.float32)

    fake = StuckEmbedder()
    svc.knowledge.embedder = fake
    svc.knowledge.ingest_text("Atlas decisions", "# Atlas\n\nWe chose Postgres for the ledger in March.")
    for (cid,) in svc.db.conn.execute("SELECT id FROM chunks").fetchall():
        svc.db.conn.execute("INSERT OR REPLACE INTO embeddings (chunk_id, model, dim, vector) VALUES (?,?,?,?)",
                            (cid, fake.key, 4, E._blob(np.asarray([1, 0, 0, 0], dtype=np.float32))))
    app = create_app(svc)

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://testserver", timeout=30) as c:
            chat = asyncio.create_task(c.post("/api/chat", json={"message": "Which database did we choose for the Atlas ledger?"}))
            while not fake.entered.is_set() and not chat.done():
                await asyncio.sleep(0.01)
            assert fake.entered.is_set(), "the chat finished without searching"
            health = await c.get("/healthz")
            during = not fake.release.is_set() and not chat.done()
            fake.release.set()
            return health, during, await chat

    health, during, chat = asyncio.run(scenario())
    assert health.status_code == 200
    assert during and not fake.gave_up                    # answered while the chat was still inside retrieval
    done = parse_sse(chat.text)[-1]
    assert done["type"] == "done" and done["citations"][0]["title"] == "Atlas decisions"
