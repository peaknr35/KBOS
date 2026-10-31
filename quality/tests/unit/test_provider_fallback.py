"""M25: a provider that's out of quota, missing a model, down or refusing the key hands the work to the next one."""

from __future__ import annotations

import httpx
import pytest

from kbos.knowledge.answer import answer_stream
from kbos.providers import ProviderError, health
from kbos.runtime import scheduler
from kbos.runtime.worker import worker_main
from kbos.services import Services
from tests.conftest import Recorder, make_settings

QUOTA = {"error": {"message": "You exceeded your current quota, please check your plan and billing details."}}


@pytest.fixture(autouse=True)
def _clean_health():
    health.reset()
    yield
    health.reset()


def _svc(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-real-0000000000")
    rec = Recorder(lambda req: httpx.Response(429, json=QUOTA))
    s = make_settings(tmp_path, models={"default": "openai", "fallback": ["openai", "stub"]})
    svc = Services(s, db_path=tmp_path / "k.sqlite", transport=rec.transport)
    svc.knowledge.ingest_text("Atlas", "# Atlas\n\nWe chose Postgres 16 for the Atlas ledger because of row-level security.")
    return svc, rec


def test_classify_and_cooldown():
    assert health.classify(ProviderError("gemini", "quota exceeded: requests per day (limit 50); resets in 3h2m", 429)) == "quota"
    assert health.classify(ProviderError("ollama", "model 'llama3.2' not found", 404)) == "missing_model"
    assert health.classify(ProviderError("ollama", "can't reach http://x:11434 (ConnectError) — is Ollama running?", 503)) == "unreachable"
    assert health.classify(ProviderError("openai", "no API key — set OPENAI_API_KEY in .env", 401)) == "auth"
    assert health.classify(ProviderError("openai", "overloaded", 529)) == "transient"
    assert health.mark("gemini", ProviderError("gemini", "quota exceeded: x; resets in 2h", 429)) == "quota"
    left = health.unhealthy()["gemini"]["until"]
    import time
    assert 7000 < left - time.time() <= 7200                # waits for the stated reset, not a fixed hour
    assert health.mark("openai", ProviderError("openai", "overloaded", 529)) is None and health.healthy("openai")


def test_fallback_order_auto_skips_stub_and_keyless(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-real-0000000000")
    s = make_settings(tmp_path, models={"default": "anthropic"})
    order = health.fallback_order(s)
    assert order[0] == "anthropic" and "openai" in order and "ollama" in order   # ollama needs no key
    assert "stub" not in order and "kimi" not in order                          # the stub is a test fake; kimi has no key


async def test_task_falls_back_without_spending_an_attempt(tmp_path, monkeypatch):
    svc, rec = _svc(tmp_path, monkeypatch)
    run = scheduler.create_run(svc, "Which database did we choose for the Atlas ledger?")
    await worker_main(svc, once=True, poll=0.01, worker_id="t")
    detail = scheduler.run_detail(svc, run["id"])
    assert detail["status"] == "done", [(t["role"], t["status"], t["error"]) for t in detail["tasks"]]
    assert all(t["attempt"] == 0 for t in detail["tasks"])
    msgs = [e["message"] for e in svc.events.since(run["id"])]
    assert any("moving to stub" in m for m in msgs) and any("Fallback: openai quota → stub" in m for m in msgs)
    calls = len(rec.requests)
    assert calls <= 3                                     # openai was tried once (plus its own short 429 retries), then skipped


async def test_all_providers_down_fails_clearly(tmp_path, monkeypatch):
    svc, _ = _svc(tmp_path, monkeypatch)
    svc.settings.models.fallback = ["openai"]
    run = scheduler.create_run(svc, "Which database did we choose for the Atlas ledger?")
    await worker_main(svc, once=True, poll=0.01, worker_id="t")
    t = scheduler.run_detail(svc, run["id"])["tasks"][0]
    assert t["status"] == "failed" and "quota" in (t["error"] or "")
    assert scheduler.retry_failed(svc) == 1               # "Retry all failed" requeues it


async def test_chat_falls_back_before_the_first_token(tmp_path, monkeypatch):
    svc, _ = _svc(tmp_path, monkeypatch)
    events = [ev async for ev in answer_stream(svc, "Which database did we choose for the Atlas ledger?")]
    done = events[-1]
    assert done["type"] == "done" and done["usage"]["provider"] == "stub" and done["citations"]
    assert any("answering with stub instead" in (e.get("message") or "") for e in events)
    again = [ev async for ev in answer_stream(svc, "And for the Atlas ledger, which database again?")]
    assert any("Fallback: openai quota → stub" in (e.get("message") or "") for e in again)   # known down: skipped up front


async def test_chat_explicit_provider_never_falls_back(tmp_path, monkeypatch):
    svc, _ = _svc(tmp_path, monkeypatch)
    events = [ev async for ev in answer_stream(svc, "Which database for Atlas?", provider="openai")]
    assert events[-1]["type"] == "error" and "quota" in events[-1]["message"]
