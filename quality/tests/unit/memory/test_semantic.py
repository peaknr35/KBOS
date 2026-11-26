"""M11 semantic memory: embeddings (mocked OpenAI-compatible endpoint) fused into search and recall."""

from __future__ import annotations

import json

import httpx

from kbos.services import Services
from tests.conftest import Recorder, make_settings

# a toy embedding space: each concept is one axis; synonyms share an axis
CONCEPTS = [("car", "automobile", "vehicle"), ("money", "budget", "price"), ("kitchen", "cabinet", "countertop"), ("cat", "kitten")]


def _vec(text: str) -> list[float]:
    t = text.lower()
    v = [float(any(w in t for w in group)) for group in CONCEPTS] + [0.01] * 4
    return v


def fake_embeddings():
    def respond(r: httpx.Request) -> httpx.Response:
        if not r.url.path.endswith("/embeddings"):
            return httpx.Response(404)
        body = json.loads(r.content)
        return httpx.Response(200, json={"data": [{"index": i, "embedding": _vec(t)} for i, t in enumerate(body["input"])]})
    return Recorder(respond)


def svc_with(tmp_path, monkeypatch, rec):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    s = make_settings(tmp_path, models={"embedding": "openai/text-embedding-3-small", "embedding_dim": 8})
    return Services(s, db_path=tmp_path / "k.sqlite", transport=rec.transport)


def test_semantic_hit_without_a_shared_keyword(tmp_path, monkeypatch):
    rec = fake_embeddings()
    svc = svc_with(tmp_path, monkeypatch, rec)
    svc.knowledge.ingest_text("Upkeep plan", "# Upkeep plan\n\nAutomobile upkeep every ten thousand kilometres.")
    svc.knowledge.ingest_text("Bakery", "# Bakery\n\nSourdough starter feeding schedule.")
    assert all(h.title != "Upkeep plan" for h in svc.knowledge.search("car service"))   # keywords alone can't find it
    from kbos.providers.embeddings import embed_pending, estimate
    assert estimate(svc)["chunks"] == 2
    out = embed_pending(svc)
    assert out["embedded"] == 2 and estimate(svc)["chunks"] == 0
    body = json.loads(rec.requests[0].content)
    assert body["dimensions"] == 8 and rec.requests[0].headers["authorization"] == "Bearer sk-test"
    hits = svc.knowledge.search("car service")
    assert hits and hits[0].title == "Upkeep plan" and hits[0].coverage >= 0.9   # found by meaning, not words


def test_semantic_memory_recall(tmp_path, monkeypatch):
    svc = svc_with(tmp_path, monkeypatch, fake_embeddings())
    svc.memory.remember("Our countertop supplier is Granite Co", kind="fact")
    svc.memory.remember("I prefer short replies", kind="preference")
    from kbos.providers.embeddings import embed_pending
    embed_pending(svc)
    assert "Granite Co" in svc.memory.recall("who supplies the kitchen?").text


def test_off_or_unreachable_falls_back_to_keywords(tmp_path, monkeypatch):
    plain = Services(make_settings(tmp_path), db_path=tmp_path / "a.sqlite")
    assert not plain.embedder.available
    plain.knowledge.ingest_text("Notes", "# Notes\n\nThe ledger uses Postgres.")
    assert plain.knowledge.search("ledger postgres")[0].title == "Notes"
    down = Recorder(lambda r: httpx.Response(500))
    svc = svc_with(tmp_path / "b", monkeypatch, down)
    svc.knowledge.ingest_text("Notes", "# Notes\n\nThe ledger uses Postgres.")
    from kbos.providers.embeddings import embed_pending
    assert embed_pending(svc)["failed"] == 1
    assert svc.knowledge.search("ledger postgres")[0].title == "Notes"      # keywords still work


def test_a_new_memory_is_found_by_meaning_right_away(tmp_path, monkeypatch):
    """No `kbos embed` or Sleep needed: the vector is made when the memory is saved."""
    svc = svc_with(tmp_path, monkeypatch, fake_embeddings())
    d = svc.memory.remember("Our countertop supplier is Granite Co", kind="fact")
    from kbos.providers.embeddings import estimate
    assert estimate(svc)["memories"] == 0                      # nothing left for the batch job
    assert svc.db.conn.execute("SELECT 1 FROM memory_embeddings WHERE memory_id=?", (d.memory_id,)).fetchone()
    assert "Granite Co" in svc.memory.recall("who supplies the kitchen?").text


def test_saving_never_waits_on_a_dead_embedder(tmp_path, monkeypatch):
    """The embedder failing doesn't stop a save, and after the first failure it isn't asked again this session."""
    rec = Recorder(lambda r: httpx.Response(503))
    svc = svc_with(tmp_path, monkeypatch, rec)
    first = svc.memory.remember("Our countertop supplier is Granite Co", kind="fact")
    second = svc.memory.remember("I prefer short replies", kind="preference")
    assert first.action == second.action == "accept"
    assert len([r for r in rec.requests if r.url.path.endswith("/embeddings")]) == 1
    from kbos.providers.embeddings import estimate
    assert estimate(svc)["memories"] == 2                      # left for `kbos embed` / Sleep
