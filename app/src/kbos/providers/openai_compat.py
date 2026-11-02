"""OpenAI Chat Completions wire format. Serves OpenAI, Kimi (Moonshot), Grok (xAI), Gemini, Ollama, and
anything else OpenAI-compatible. Base URL and model come from settings."""

from __future__ import annotations

import json
import re
import time
from typing import AsyncIterator

from .base import ChatRequest, Chunk, Completion, Provider, ProviderError


class OpenAICompatProvider(Provider):
    def _headers(self) -> dict[str, str]:
        h = {"Content-Type": "application/json"}
        if self.api_key:
            h["Authorization"] = f"Bearer {self.api_key}"
        return h

    def _body(self, req: ChatRequest, stream: bool) -> dict:
        msgs = ([{"role": "system", "content": req.system}] if req.system else []) + req.messages
        body = {
            "model": self.model_for(req),
            "messages": msgs,
            "max_tokens": req.max_tokens,
            "temperature": req.temperature,
            "stream": stream,
        }
        if "api.openai.com" in self.cfg.base_url:
            # OpenAI reasoning-era models take max_completion_tokens and only the default temperature.
            body["max_completion_tokens"] = body.pop("max_tokens")
            body.pop("temperature")
        if stream:
            body["stream_options"] = {"include_usage": True}
        if req.json_mode:
            body["response_format"] = {"type": "json_object"}
        body.update(req.extra)
        return body

    def _url(self) -> str:
        return self.cfg.base_url.rstrip("/") + "/chat/completions"

    async def _complete(self, req: ChatRequest) -> Completion:
        start = time.perf_counter()
        async with self.client() as c:
            r = await c.post(self._url(), headers=self._headers(), json=self._body(req, stream=False))
        if r.status_code >= 400:
            raise ProviderError(self.name, _error_text(r.text), r.status_code)
        data = r.json()
        text = (data.get("choices") or [{}])[0].get("message", {}).get("content") or ""
        usage = data.get("usage") or {}
        tin, tout = usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)
        return self.done(text, self.model_for(req), tin, tout, int((time.perf_counter() - start) * 1000), _cached(usage),
                         reported_model=data.get("model") or self.model_for(req))

    async def _stream(self, req: ChatRequest) -> AsyncIterator[Chunk]:
        start = time.perf_counter()
        parts: list[str] = []
        tin = tout = cached = 0
        thought = False
        async with self.client() as c:
            async with c.stream("POST", self._url(), headers=self._headers(), json=self._body(req, stream=True)) as r:
                if r.status_code >= 400:
                    raise ProviderError(self.name, _error_text((await r.aread()).decode()), r.status_code)
                async for line in r.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    payload = line[5:].strip()
                    if payload == "[DONE]":
                        break
                    try:
                        data = json.loads(payload)
                    except json.JSONDecodeError:
                        continue
                    if data.get("usage"):
                        tin = data["usage"].get("prompt_tokens", tin)
                        tout = data["usage"].get("completion_tokens", tout)
                        cached = _cached(data["usage"]) or cached
                    for choice in data.get("choices") or []:
                        d = choice.get("delta") or {}
                        delta = d.get("content")
                        if delta:
                            parts.append(delta)
                            yield Chunk(delta=delta)
                        elif d.get("reasoning") or d.get("reasoning_content"):
                            thought = True
        if thought and not "".join(parts).strip():   # M68: a thinking model that only reasoned is a failure, not a blank
            raise ProviderError(self.name, "the model only produced reasoning and no answer (a thinking model ran out of "
                                           "tokens, or needs thinking turned off)", 502)
        yield Chunk(completion=self.done("".join(parts), self.model_for(req), tin, tout, int((time.perf_counter() - start) * 1000), cached))


def _cached(usage: dict) -> int:
    """OpenAI reports prompt tokens served from its automatic prefix cache here (part of prompt_tokens)."""
    return int(((usage.get("prompt_tokens_details") or {}).get("cached_tokens")) or 0)


QUOTA = re.compile(r"limit: (?P<limit>\d+).*?description: (?P<what>[^.]+)\..*?retry in (?P<retry>[\dhms]+)", re.S)


def _error_text(body: str) -> str:
    try:
        data = json.loads(body)
        if isinstance(data, list) and data:   # Gemini wraps the error object in a list
            data = data[0]
        err = data.get("error")
        msg = str(err.get("message", err)) if isinstance(err, dict) else str(err or "")
    except (json.JSONDecodeError, AttributeError):
        msg = ""
    q = QUOTA.search(msg)
    if q:   # Gemini quota: say which limit and when it resets, instead of the cut-off boilerplate
        return f"quota exceeded: {q['what'].strip()} (limit {q['limit']}); resets in {q['retry']}"
    return (msg or body)[:300]
