"""HTTP surface for runs, SSE replay, stateless research, compare, brainstorm."""

from __future__ import annotations

import asyncio

from fastapi.testclient import TestClient

from kbos.api.app import create_app
from kbos.runtime.worker import worker_main
from kbos.services import Services
from tests.conftest import make_settings
from tests.integration.test_chat_api import parse_sse


def client(tmp_path, **ov):
    svc = Services(make_settings(tmp_path, **ov), db_path=tmp_path / "k.sqlite")
    return TestClient(create_app(svc)), svc


def test_run_lifecycle_and_event_replay(tmp_path, monkeypatch):
    monkeypatch.delenv("KBOS_API_TOKEN", raising=False)
    c, svc = client(tmp_path)
    run = c.post("/api/runs", json={"goal": "Compare SQLite FTS5 and vector search"}).json()
    asyncio.run(worker_main(svc, once=True, poll=0.01))
    detail = c.get(f"/api/runs/{run['id']}").json()
    assert detail["status"] == "done" and detail["report"]["markdown"]
    all_events = parse_sse(c.get(f"/api/runs/{run['id']}/events").text)
    assert all_events[-1] == {"status": "done"}
    # reconnect from the middle: only later events come back
    mid = all_events[len(all_events) // 2]["id"]
    later = parse_sse(c.get(f"/api/runs/{run['id']}/events", headers={"Last-Event-ID": str(mid)}).text)
    assert later[0]["id"] == mid + 1
    board = c.get("/api/workers").json()
    assert {t["role"] for t in board} >= {"director", "researcher", "writer", "verifier"}


def test_report_artifact_and_html_csp(tmp_path, monkeypatch):
    monkeypatch.delenv("KBOS_API_TOKEN", raising=False)
    c, svc = client(tmp_path)
    art = svc.artifacts.save(None, None, "html", "Deck", "<html><body><h1>Hi</h1></body></html>", mime="text/html")
    r = c.get(f"/api/artifacts/{art['id']}")
    assert r.status_code == 200 and "default-src 'none'" in r.headers["content-security-policy"]


def test_research_stream_endpoint_public_mode_byok(tmp_path):
    c, _ = client(tmp_path, server={"mode": "public"})
    events = parse_sse(c.post("/api/research/stream", json={"question": "What is BM25?"}).text)
    types = [e["type"] for e in events]
    assert types[0] == "stage" and "final_report" in types and types[-1] == "done"
    assert c.post("/api/runs", json={"goal": "x y z"}).status_code == 404   # durable runs are personal-mode only


def test_research_stream_reports_missing_key(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-server-key-not-used-in-public")
    c, _ = client(tmp_path, server={"mode": "public"})
    events = parse_sse(c.post("/api/research/stream", json={"question": "What is BM25?"}, headers={"X-Provider": "openai"}).text)
    assert any(e["type"] == "error" and "X-Provider-Key" in e["message"] for e in events)


def test_compare_two_targets_with_frozen_evidence(tmp_path, monkeypatch):
    monkeypatch.delenv("KBOS_API_TOKEN", raising=False)
    c, svc = client(tmp_path)
    svc.knowledge.ingest_text("Ledger", "# Ledger\n\nThe ledger runs on Postgres 16.")
    r = c.post("/api/compare", json={"prompt": "What does the ledger run on?", "targets": [{"provider": "stub"}, {"provider": "stub", "model": "stub-2"}]})
    events = parse_sse(r.text)
    assert events[0]["frozen"] is True and events[0]["items"]
    results = [e for e in events if "latency_ms" in e]
    assert len(results) == 2 and all(e["citations"] for e in results)


def test_brain_stats_and_system_activity(tmp_path, monkeypatch):
    monkeypatch.delenv("KBOS_API_TOKEN", raising=False)
    c, svc = client(tmp_path)
    c.post("/api/knowledge/notes", json={"title": "Atlas", "text": "# Atlas\n\nPostgres for the ledger."})
    c.post("/api/memory", json={"text": "Prefer concise answers", "kind": "preference"})
    stats = c.get("/api/brain").json()
    assert stats["documents"] == 1 and stats["memories"] == 1 and stats["last_event_id"] >= 2
    types = [e["type"] for e in svc.events.since("_system")]
    assert types == ["ingest", "memory"]   # what makes the hippocampus / temporal lobe fire in the dashboard


def test_brainstorm_returns_spec_markdown(tmp_path, monkeypatch):
    monkeypatch.delenv("KBOS_API_TOKEN", raising=False)
    c, _ = client(tmp_path)
    spec = c.post("/api/brainstorm", json={"idea": "a demo deck for my project"}).json()["spec"]
    assert spec.startswith("# ") and "## Research questions" in spec
