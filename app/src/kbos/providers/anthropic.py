"""Anthropic Messages API wire format (https://api.anthropic.com/v1/messages)."""

from __future__ import annotations

import json
import time
from typing import AsyncIterator

from .base import ChatRequest, Chunk, Completion, Provider, ProviderError

API_VERSION = "2023-06-01"
# Current Claude models think by default, and thinking counts against max_tokens — leave room for it before the answer.
MIN_MAX_TOKENS = 8000


class AnthropicProvider(Provider):
    def _headers(self) -> dict[str, str]:
        return {"x-api-key": self.api_key, "anthropic-version": API_VERSION, "content-type": "application/json"}

    def _body(self, req: ChatRequest, stream: bool) -> dict:
        system = req.system
        if req.json_mode:
            system = (system + "\n\n" if system else "") + "Respond with a single JSON object and nothing else."
        # No temperature/top_p/top_k: the Messages API rejects them (400) on current Claude models.
        body = {
            "model": self.model_for(req),
            "max_tokens": max(req.max_tokens, MIN_MAX_TOKENS),
            "messages": req.messages,
            "stream": stream,
        }
        if system:
            body["system"] = system
        body.update(req.extra)
        return body

    def _url(self) -> str:
        return (self.cfg.base_url or "https://api.anthropic.com").rstrip("/") + "/v1/messages"

    async def _complete(self, req: ChatRequest) -> Completion:
        start = time.perf_counter()
        async with self.client() as c:
            r = await c.post(self._url(), headers=self._headers(), json=self._body(req, stream=False))
        if r.status_code >= 400:
            raise ProviderError(self.name, _error_text(r.text), r.status_code)
        data = r.json()
        text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
        usage = data.get("usage") or {}
        model = self.model_for(req)
        tin, tout = usage.get("input_tokens", 0), usage.get("output_tokens", 0)
        return Completion(text, self.name, data.get("model", model), tin, tout,
                          int((time.perf_counter() - start) * 1000), self.cost(model, tin, tout))

    async def _stream(self, req: ChatRequest) -> AsyncIterator[Chunk]:
        start = time.perf_counter()
        parts: list[str] = []
        tin = tout = 0
        async with self.client() as c:
            async with c.stream("POST", self._url(), headers=self._headers(), json=self._body(req, stream=True)) as r:
                if r.status_code >= 400:
                    raise ProviderError(self.name, _error_text((await r.aread()).decode()), r.status_code)
                async for line in r.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    try:
                        ev = json.loads(line[5:].strip())
                    except json.JSONDecodeError:
                        continue
                    t = ev.get("type")
                    if t == "message_start":
                        tin = ev.get("message", {}).get("usage", {}).get("input_tokens", 0)
                    elif t == "content_block_delta" and ev.get("delta", {}).get("type") == "text_delta":
                        d = ev["delta"].get("text", "")
                        parts.append(d)
                        yield Chunk(delta=d)
                    elif t == "message_delta":
                        tout = ev.get("usage", {}).get("output_tokens", tout)
                    elif t == "error":
                        raise ProviderError(self.name, str(ev.get("error", {}).get("message", "stream error")))
        model = self.model_for(req)
        yield Chunk(completion=Completion("".join(parts), self.name, model, tin, tout,
                                          int((time.perf_counter() - start) * 1000), self.cost(model, tin, tout)))


def _error_text(body: str) -> str:
    try:
        return str(json.loads(body).get("error", {}).get("message", body))[:300]
    except (json.JSONDecodeError, AttributeError):
        return body[:300]
