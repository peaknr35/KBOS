"""M50: the stable part of a prompt goes first and is cached; cached tokens and $ saved are read and priced."""

from __future__ import annotations

import json

import httpx
import pytest

from kbos.providers import ChatRequest, get_provider
from tests.conftest import Recorder

STABLE = "You are KBOS. " + "Rule. " * 1200          # well past the size Anthropic caches
REQ = ChatRequest(messages=[{"role": "user", "content": "hi"}], system=STABLE + "\n\n<evidence>today's passages</evidence>",
                  cache_prefix=STABLE)


async def test_anthropic_caches_the_stable_block_and_reads_cache_usage(settings, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test")
    rec = Recorder(lambda r: httpx.Response(200, json={
        "model": "claude-test", "content": [{"type": "text", "text": "hello"}],
        "usage": {"input_tokens": 200, "cache_read_input_tokens": 1800, "cache_creation_input_tokens": 0, "output_tokens": 50}}))
    p = get_provider(settings, "anthropic", transport=rec.transport)
    p.cfg.prices = {p.cfg.model: [3.0, 15.0, 0.3, 3.75]}
    out = await p.complete(REQ)
    body = json.loads(rec.requests[0].content)
    assert body["system"][0]["text"] == STABLE and body["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert "today's passages" in body["system"][1]["text"] and "cache_control" not in body["system"][1]
    assert out.tokens_in == 2000 and out.tokens_cached == 1800                       # all prompt tokens, cached share
    assert out.cost_usd == pytest.approx((200 * 3.0 + 1800 * 0.3 + 50 * 15.0) / 1e6)
    assert out.saved_usd == pytest.approx(1800 * (3.0 - 0.3) / 1e6)


async def test_a_short_prefix_is_sent_as_plain_text(settings, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test")
    rec = Recorder(lambda r: httpx.Response(200, json={"content": [{"type": "text", "text": "ok"}], "usage": {}}))
    p = get_provider(settings, "anthropic", transport=rec.transport)
    await p.complete(ChatRequest(messages=[{"role": "user", "content": "hi"}], system="short rules\n\nrest", cache_prefix="short rules"))
    assert json.loads(rec.requests[0].content)["system"] == "short rules\n\nrest"   # too small to cache: unchanged


async def test_openai_reports_cached_prompt_tokens(settings, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-aaaaaaaaaaaaaaaaaaaa")
    rec = Recorder(lambda r: httpx.Response(200, json={
        "model": "gpt-test", "choices": [{"message": {"content": "hello"}}],
        "usage": {"prompt_tokens": 2000, "completion_tokens": 100, "prompt_tokens_details": {"cached_tokens": 1536}}}))
    p = get_provider(settings, "openai", transport=rec.transport)
    out = await p.complete(REQ)
    body = json.loads(rec.requests[0].content)
    assert body["messages"][0]["content"].startswith(STABLE)                          # the stable part leads the prompt
    assert out.tokens_in == 2000 and out.tokens_cached == 1536


def test_without_a_cached_rate_nothing_is_assumed(settings, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-aaaaaaaaaaaaaaaaaaaa")
    p = get_provider(settings, "openai")
    p.cfg.prices = {"m": [1.0, 2.0]}
    assert p.cost("m", 1000, 0, cached=800) == pytest.approx(1000 / 1e6)          # full input price
    assert p.saved("m", 800) == 0.0


def test_chat_puts_kbos_rules_first(services, monkeypatch):
    import asyncio

    from kbos.knowledge.answer import SYSTEM, answer_stream
    services.knowledge.ingest_text("Atlas", "# Atlas\n\nWe chose Postgres for the Atlas ledger.")
    seen = {}
    llm = services.provider()
    orig = llm.stream

    def spy(req):
        seen["req"] = req
        return orig(req)
    llm.stream = spy
    monkeypatch.setattr(services, "provider", lambda *a, **k: llm)

    async def go():
        return [ev async for ev in answer_stream(services, "Which database did we choose for the Atlas ledger?", use_web=False)]
    done = asyncio.run(go())[-1]
    req = seen["req"]
    assert req.system.startswith(SYSTEM) and req.cache_prefix.startswith(SYSTEM) and req.system.startswith(req.cache_prefix)
    assert "Postgres" not in req.cache_prefix and done["context"]["cache"]["stable_prefix_tokens"] > 0   # no evidence in it
