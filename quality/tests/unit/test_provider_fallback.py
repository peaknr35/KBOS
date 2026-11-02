"""M25: a provider that's out of quota, missing a model, down or refusing the key hands the work to the next one."""

from __future__ import annotations

import httpx
import pytest

from kbos.knowledge.answer import answer_stream
from kbos.providers import ProviderError, health
from kbos.runtime import scheduler
from kbos.runtime.worker import worker_main
from kbos.services import Services
from tests.conftest import Recorder, make_settings, sse_body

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


# ---------------- audit 2026-10-31: a missing key or a dead cheap model never ends in a blank answer ----------------

def _ask_events(svc, q, **kw):
    import asyncio

    from kbos.knowledge.answer import answer_stream

    async def go():
        return [e async for e in answer_stream(svc, q, use_web=False, notes="always", **kw)]
    return asyncio.run(go())


def test_a_default_without_its_key_falls_back(tmp_path):
    from kbos.services import Services
    from tests.conftest import make_settings
    s = make_settings(tmp_path, privacy={"level": "hybrid"})
    s.models.default, s.models.fallback = "anthropic", ["stub"]      # a fresh install: Anthropic, no key yet
    svc = Services(s, db_path=tmp_path / "k.sqlite")
    svc.knowledge.ingest_text("Atlas", "# Atlas\n\nWe picked Postgres for the ledger.")
    evs = _ask_events(svc, "What did we pick for the Atlas ledger?")
    assert any("isn't set up" in e.get("message", "") for e in evs) and evs[-1]["type"] == "done"
    assert _ask_events(svc, "What did we pick?", provider="anthropic")[-1]["type"] == "error"   # you chose it: no switch


def test_a_dead_cheap_model_goes_back_to_the_main_one(tmp_path, monkeypatch):
    from kbos.knowledge import router
    from kbos.services import Services
    from tests.conftest import make_settings
    svc = Services(make_settings(tmp_path), db_path=tmp_path / "k.sqlite")
    svc.knowledge.ingest_text("Atlas", "# Atlas\n\nWe picked Postgres for the ledger.")
    real = router.route

    def cheap(*a, **k):
        r = real(*a, **k)
        r.cheap, r.provider, r.model = True, "ollama", "qwen-tiny"     # Ollama isn't reachable in tests
        return r
    monkeypatch.setattr(router, "route", cheap)
    evs = _ask_events(svc, "What did we pick for the Atlas ledger?")
    assert evs[-1]["type"] == "done" and evs[-1]["usage"]["provider"] == "stub"


def test_kbos_ask_never_prints_a_blank_screen(tmp_path, monkeypatch):
    import argparse

    import pytest as _pytest

    from kbos.cli import main as cli
    from kbos.services import Services
    from tests.conftest import make_settings
    s = make_settings(tmp_path)
    s.models.default = "anthropic"
    s.providers = {k: v for k, v in s.providers.items() if k in ("anthropic",)}
    monkeypatch.setattr(cli, "_svc", lambda: Services(s, db_path=tmp_path / "k.sqlite"))
    with _pytest.raises(SystemExit) as out:
        cli.cmd_ask(argparse.Namespace(question="anything", provider=None, no_web=True))   # not main(): no logging setup
    assert "Couldn't answer" in str(out.value) and "kbos doctor" in str(out.value)


# ---------------- M68 pre-sale gate: an empty reply or a crash never ends in a blank answer ----------------

def _silent_stub(monkeypatch, *, only=None):
    """Make the stub write nothing (all calls, or only the first `only` calls)."""
    from kbos.providers.stub import StubProvider
    real = StubProvider.stream
    calls = {"n": 0}

    async def silent(self, req):
        calls["n"] += 1
        if only is None or calls["n"] <= only:
            from kbos.providers.base import Chunk
            yield Chunk(delta="  ")
            return
        async for ch in real(self, req):
            yield ch
    monkeypatch.setattr(StubProvider, "stream", silent)


def test_an_empty_reply_is_an_error_not_a_blank(tmp_path, monkeypatch):
    from kbos.services import Services
    from tests.conftest import make_settings
    s = make_settings(tmp_path)
    s.models.fallback = ["stub"]                  # nothing else to fall back to
    svc = Services(s, db_path=tmp_path / "k.sqlite")
    svc.knowledge.ingest_text("Atlas", "# Atlas\n\nWe picked Postgres for the ledger.")
    _silent_stub(monkeypatch)
    for notes in ("always", "never"):
        import asyncio

        from kbos.knowledge.answer import answer_stream

        async def go():
            return [e async for e in answer_stream(svc, "What did we pick for the Atlas ledger?", use_web=False, notes=notes)]
        evs = asyncio.run(go())
        assert evs[-1]["type"] == "error" and "empty answer" in evs[-1]["message"]
        assert not any(e["type"] == "done" and not (e.get("answer") or "").strip() for e in evs)


def test_an_empty_reply_falls_back_to_the_next_model(tmp_path, monkeypatch):
    from kbos.config import ProviderCfg
    from kbos.services import Services
    from tests.conftest import make_settings
    s = make_settings(tmp_path)
    s.providers["stub2"] = ProviderCfg(kind="stub", model="stub-2", local=True)
    s.models.fallback = ["stub2"]
    svc = Services(s, db_path=tmp_path / "k.sqlite")
    svc.knowledge.ingest_text("Atlas", "# Atlas\n\nWe picked Postgres for the ledger.")
    _silent_stub(monkeypatch, only=1)
    evs = _ask_events(svc, "What did we pick for the Atlas ledger?")
    assert evs[-1]["type"] == "done" and evs[-1]["answer"].strip() and evs[-1]["usage"]["provider"] == "stub2"


def test_a_crash_inside_the_answer_still_ends_the_stream(tmp_path, monkeypatch):
    from kbos.services import Services
    from tests.conftest import make_settings
    svc = Services(make_settings(tmp_path), db_path=tmp_path / "k.sqlite")
    svc.knowledge.ingest_text("Atlas", "# Atlas\n\nWe picked Postgres for the ledger.")

    def boom(*a, **k):
        raise RuntimeError("index exploded")
    monkeypatch.setattr(type(svc.knowledge), "evidence", boom)
    evs = _ask_events(svc, "What did we pick for the Atlas ledger?")
    assert evs[-1]["type"] == "error" and "index exploded" in evs[-1]["message"]


def test_a_thinking_model_that_only_reasoned_is_an_error(tmp_path):
    import asyncio

    import httpx

    from kbos.providers.base import ChatRequest, ProviderError
    from kbos.providers.openai_compat import OpenAICompatProvider
    from kbos.config import ProviderCfg
    body = sse_body([{"choices": [{"delta": {"reasoning": "hmm, let me think"}}]}])
    t = httpx.MockTransport(lambda r: httpx.Response(200, content=body, headers={"content-type": "text/event-stream"}))
    p = OpenAICompatProvider("ollama", ProviderCfg(kind="openai_compat", base_url="http://x/v1", model="qwen3", local=True),
                             transport=t)

    async def go():
        return [c async for c in p.stream(ChatRequest(messages=[{"role": "user", "content": "hi"}]))]
    import pytest as _pytest
    with _pytest.raises(ProviderError, match="only produced reasoning"):
        asyncio.run(go())
