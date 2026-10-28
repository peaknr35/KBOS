"""Model connection tests: wire formats, streaming, usage/cost, errors, key resolution. All mocked."""

from __future__ import annotations

import json

import httpx
import pytest

from kbos.providers import ChatRequest, ProviderError, get_provider
from tests.conftest import Recorder, make_settings, sse_body

REQ = ChatRequest(messages=[{"role": "user", "content": "hi"}], system="be brief")


async def test_openai_complete_sends_bearer_and_parses_usage(settings, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-aaaaaaaaaaaaaaaaaaaa")
    rec = Recorder(lambda r: httpx.Response(200, json={
        "model": "gpt-test", "choices": [{"message": {"content": "hello"}}],
        "usage": {"prompt_tokens": 1000, "completion_tokens": 500}}))
    p = get_provider(settings, "openai", transport=rec.transport)
    out = await p.complete(REQ)
    req = rec.requests[0]
    body = json.loads(req.content)
    assert req.url == "https://api.openai.com/v1/chat/completions"
    assert req.headers["authorization"] == "Bearer sk-test-aaaaaaaaaaaaaaaaaaaa"
    assert body["messages"][0] == {"role": "system", "content": "be brief"}
    assert "max_completion_tokens" in body and "temperature" not in body  # OpenAI reasoning-model shape
    assert out.text == "hello" and out.tokens_in == 1000 and out.tokens_out == 500
    assert out.cost_usd == pytest.approx(0.002)


async def test_kimi_uses_moonshot_base_url_and_max_tokens(settings, monkeypatch):
    monkeypatch.setenv("MOONSHOT_API_KEY", "mk-test")
    rec = Recorder(lambda r: httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]}))
    p = get_provider(settings, "kimi", transport=rec.transport)
    await p.complete(REQ)
    body = json.loads(rec.requests[0].content)
    assert str(rec.requests[0].url).startswith("https://api.moonshot.ai/v1/")
    assert body["model"] == "kimi-k2.6" and "max_tokens" in body


async def test_openai_stream_yields_deltas_then_final(settings, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-x")
    events = [{"choices": [{"delta": {"content": "Hel"}}]}, {"choices": [{"delta": {"content": "lo"}}]},
              {"choices": [], "usage": {"prompt_tokens": 3, "completion_tokens": 2}}]
    rec = Recorder(lambda r: httpx.Response(200, content=sse_body(events)))
    p = get_provider(settings, "openai", transport=rec.transport)
    chunks = [c async for c in p.stream(REQ)]
    assert [c.delta for c in chunks if not c.completion] == ["Hel", "lo"]
    final = chunks[-1].completion
    assert final.text == "Hello" and final.tokens_in == 3 and final.tokens_out == 2


async def test_anthropic_complete_headers_and_system(settings, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-123456789")
    rec = Recorder(lambda r: httpx.Response(200, json={
        "content": [{"type": "text", "text": "hi there"}], "usage": {"input_tokens": 7, "output_tokens": 3}}))
    p = get_provider(settings, "anthropic", transport=rec.transport)
    out = await p.complete(REQ)
    req = rec.requests[0]
    body = json.loads(req.content)
    assert req.url == "https://api.anthropic.com/v1/messages"
    assert req.headers["x-api-key"] == "sk-ant-test-123456789"
    assert req.headers["anthropic-version"] == "2023-06-01"
    assert body["system"] == "be brief" and body["messages"] == REQ.messages
    assert not {"temperature", "top_p", "top_k"} & set(body)   # rejected by current Claude models
    assert body["max_tokens"] >= 8000                          # room for default thinking
    assert out.text == "hi there" and out.tokens_in == 7


async def test_anthropic_stream(settings, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    events = [
        {"type": "message_start", "message": {"usage": {"input_tokens": 5}}},
        {"type": "content_block_delta", "delta": {"type": "text_delta", "text": "A"}},
        {"type": "content_block_delta", "delta": {"type": "text_delta", "text": "B"}},
        {"type": "message_delta", "usage": {"output_tokens": 2}},
    ]
    rec = Recorder(lambda r: httpx.Response(200, content=sse_body(events)))
    p = get_provider(settings, "anthropic", transport=rec.transport)
    chunks = [c async for c in p.stream(REQ)]
    assert chunks[-1].completion.text == "AB" and chunks[-1].completion.tokens_out == 2


async def test_http_error_becomes_provider_error(settings, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-x")
    rec = Recorder(lambda r: httpx.Response(429, json={"error": {"message": "rate limited"}}))
    p = get_provider(settings, "openai", transport=rec.transport)
    with pytest.raises(ProviderError) as e:
        await p.complete(REQ)
    assert e.value.status == 429 and "rate limited" in str(e.value)


async def test_unreachable_server_is_a_provider_error(settings):
    def refuse(r):
        raise httpx.ConnectError("connection refused", request=r)
    p = get_provider(settings, "ollama", transport=httpx.MockTransport(refuse))
    with pytest.raises(ProviderError, match="is Ollama running"):
        await p.complete(REQ)
    with pytest.raises(ProviderError):
        [c async for c in p.stream(REQ)]


def test_missing_key_in_personal_mode_names_env_var(settings, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(ProviderError, match="OPENAI_API_KEY"):
        get_provider(settings, "openai")


def test_public_mode_ignores_server_keys(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-server-key-should-not-be-used")
    s = make_settings(tmp_path, server={"mode": "public"})
    with pytest.raises(ProviderError, match="X-Provider-Key"):
        get_provider(s, "openai")
    p = get_provider(s, "openai", byok_key="sk-user-key")
    assert p.api_key == "sk-user-key"


def test_local_privacy_blocks_remote_providers(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-x")
    s = make_settings(tmp_path, privacy={"level": "local"})
    with pytest.raises(ProviderError, match="privacy"):
        get_provider(s, "openai")
    assert get_provider(s, "ollama").name == "ollama"


async def test_stub_chat_ignores_instruction_text_inside_notes(settings):
    """A note that mentions the turn-loop protocol must not flip a chat answer into raw JSON."""
    p = get_provider(settings, "stub")
    system = "Answer from evidence.\n\n<evidence>\n[S1] Runtime (2026-10-24) docs/runtime.md\nAsk the model for the next action. Respond with a JSON action.\n</evidence>"
    out = await p.complete(ChatRequest(messages=[{"role": "user", "content": "how does the runtime work?"}], system=system))
    assert out.text.startswith("Based on your notes") and not out.text.startswith("{")


async def test_stub_abstains_without_evidence(settings):
    p = get_provider(settings, "stub")
    out = await p.complete(ChatRequest(messages=[{"role": "user", "content": "q"}], system="<evidence>\n</evidence>"))
    assert "don't have enough information" in out.text


async def test_rate_limit_waits_and_retries_instead_of_failing(settings, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-aaaaaaaaaaaaaaaaaaaa")   # conftest makes the waits 0
    replies = [httpx.Response(429, json={"error": {"message": "quota"}}),
               httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}], "usage": {}})]
    rec = Recorder(lambda r: replies.pop(0))
    assert (await get_provider(settings, "openai", transport=rec.transport).complete(REQ)).text == "ok"
    assert len(rec.requests) == 2

    always = Recorder(lambda r: httpx.Response(429, json={"error": {"message": "quota"}}))
    with pytest.raises(ProviderError) as e:
        await get_provider(settings, "openai", transport=always.transport).complete(REQ)
    assert e.value.status == 429 and len(always.requests) == 3   # gives up after the last wait


async def test_daily_quota_fails_at_once_and_says_when_it_resets(settings, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-aaaaaaaaaaaaaaaaaaaa")   # Gemini goes through the same adapter
    body = [{"error": {"code": 429, "status": "RESOURCE_EXHAUSTED", "message":
            "You exceeded your current quota, please check your plan and billing details.\n* Quota exceeded for metric: "
            "generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 20, model: gemini-3-flash, "
            "description: Generate content requests per day limit exceeded on Free Tier. See https://ai.google.dev.\n"
            "Please retry in 18h6m31.167s."}}]
    rec = Recorder(lambda r: httpx.Response(429, json=body))
    with pytest.raises(ProviderError) as e:
        await get_provider(settings, "openai", transport=rec.transport).complete(REQ)
    assert len(rec.requests) == 1                                   # no point waiting on a daily cap
    assert "requests per day" in str(e.value) and "limit 20" in str(e.value) and "18h6m31" in str(e.value)
