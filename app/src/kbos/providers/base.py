"""Provider interface. Every model backend returns the same Completion / stream chunks."""

from __future__ import annotations

import asyncio
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import AsyncIterator, Callable

import httpx

from ..config import ProviderCfg

RATE_LIMIT_WAITS = (10, 30, 60)   # seconds between retries of a 429 reply; most per-minute caps reset within a minute


@dataclass
class Completion:
    text: str
    provider: str
    model: str
    tokens_in: int = 0
    tokens_out: int = 0
    latency_ms: int = 0
    cost_usd: float = 0.0
    tokens_cached: int = 0           # prompt tokens the provider served from its cache (part of tokens_in)
    tokens_cache_write: int = 0      # prompt tokens written to the cache this call (part of tokens_in)
    saved_usd: float = 0.0           # what the cached tokens would have cost at the normal input price, minus what they did


@dataclass
class Chunk:
    """A streamed piece: `delta` text, or the final `completion` (exactly once, last)."""

    delta: str = ""
    completion: Completion | None = None


@dataclass
class ChatRequest:
    messages: list[dict]                 # [{"role": "user"|"assistant", "content": str}]
    system: str = ""
    model: str = ""
    max_tokens: int = 1500
    temperature: float = 0.2
    json_mode: bool = False
    extra: dict = field(default_factory=dict)
    cache_prefix: str = ""               # the start of `system` that is the same on every call (M50): providers cache it


class ProviderError(Exception):
    def __init__(self, provider: str, message: str, status: int | None = None):
        super().__init__(f"{provider}: {message}")
        self.provider, self.status = provider, status


class Provider(ABC):
    # Set by Services.provider (owner's keys only, not BYOK): () -> why paid calls must stop, or None. Past [budget]
    # hard_daily_usd every paid call is refused here, so no route, worker or tool can spend around the cap.
    spend_gate: Callable[[], str | None] | None = None

    def __init__(self, name: str, cfg: ProviderCfg, api_key: str = "", transport: httpx.AsyncBaseTransport | None = None):
        self.name, self.cfg, self.api_key = name, cfg, api_key
        self._transport = transport

    def _check_spend(self) -> None:
        if self.cfg.local or self.spend_gate is None:
            return
        why = self.spend_gate()
        if why:
            raise ProviderError(self.name, f"not sent: {why}", 402)

    def client(self, timeout: float = 120.0) -> httpx.AsyncClient:
        return httpx.AsyncClient(transport=self._transport, timeout=timeout)

    def model_for(self, req: ChatRequest) -> str:
        return req.model or self.cfg.model

    def cost(self, model: str, tokens_in: int, tokens_out: int, cached: int = 0, cache_write: int = 0) -> float:
        """USD for one call. prices[model] = [input, output, cached input?, cache write?] per million tokens; without the
        optional rates, cached and written tokens cost the normal input price (no discount is assumed)."""
        price = self.cfg.prices.get(model)
        if not price:
            return 0.0
        p_in, p_out = price[0], price[1]
        p_read = price[2] if len(price) > 2 else p_in
        p_write = price[3] if len(price) > 3 else p_in
        plain = max(0, tokens_in - cached - cache_write)
        return round((plain * p_in + cached * p_read + cache_write * p_write + tokens_out * p_out) / 1e6, 6)

    def saved(self, model: str, cached: int) -> float:
        price = self.cfg.prices.get(model)
        if not price or not cached or len(price) < 3:
            return 0.0
        return round(cached * (price[0] - price[2]) / 1e6, 6)

    def done(self, text: str, model: str, tin: int, tout: int, ms: int, cached: int = 0, write: int = 0,
             reported_model: str | None = None) -> Completion:
        """A Completion with cost and cache savings worked out the same way for every provider."""
        return Completion(text, self.name, reported_model or model, tin, tout, ms, self.cost(model, tin, tout, cached, write),
                          cached, write, self.saved(model, cached))

    # Public API: network failures always surface as ProviderError (never a raw httpx exception).
    async def complete(self, req: ChatRequest) -> Completion:
        self._check_spend()
        for wait in (*RATE_LIMIT_WAITS, None):
            try:
                return await self._complete(req)
            except httpx.HTTPError as exc:
                raise self._unreachable(exc) from exc
            except ProviderError as exc:
                # rate limited (e.g. a free tier's per-minute cap): wait, don't fail the task. A daily cap won't lift in a minute.
                if exc.status != 429 or wait is None or "per day" in str(exc).lower():
                    raise
                await asyncio.sleep(wait)

    async def stream(self, req: ChatRequest) -> AsyncIterator[Chunk]:
        self._check_spend()
        try:
            async for ch in self._stream(req):
                yield ch
        except httpx.HTTPError as exc:
            raise self._unreachable(exc) from exc

    def _unreachable(self, exc: Exception) -> ProviderError:
        where = self.cfg.base_url or self.name
        hint = " — is Ollama running?" if "11434" in where else ""
        return ProviderError(self.name, f"can't reach {where} ({type(exc).__name__}){hint}", 503)

    # Adapter API
    async def _complete(self, req: ChatRequest) -> Completion:
        """Default: drain the stream. Adapters may override with a non-streaming call."""
        start = time.perf_counter()
        parts: list[str] = []
        final: Completion | None = None
        async for ch in self._stream(req):
            if ch.completion:
                final = ch.completion
            else:
                parts.append(ch.delta)
        if final is None:
            final = Completion("".join(parts), self.name, self.model_for(req))
        final.latency_ms = final.latency_ms or int((time.perf_counter() - start) * 1000)
        return final

    @abstractmethod
    def _stream(self, req: ChatRequest) -> AsyncIterator[Chunk]: ...

    async def ping(self) -> bool:
        """Cheap connectivity check used by /readyz and `kbos install`."""
        await self.complete(ChatRequest(messages=[{"role": "user", "content": "ping"}], max_tokens=5))
        return True
