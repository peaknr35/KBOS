"""The Judge subagent — Jev (TypeSafe's decision model) as KBOS's fast, calibrated "System One".

LLM agents (director, researcher, writer, verifier) think slowly in text. The Judge answers narrow typed questions
instantly with probabilities, so code — not a prompt — makes the decision. Questions + thresholds: `questions.py`.

Rules (from TypeSafe's guidance, enforced here):
- A failed call is an ERROR, never a "no": callers get JudgeUnavailable and fall back to KBOS's heuristics.
- Off unless TYPESAFE_API_KEY is set, privacy level isn't "local", and mode is personal (public mode stores nothing
  and never uses the owner's keys).
- Never send secrets: callers strip key-shaped text first (logging_setup.looks_secret / redact).
- Every call is logged as a `usage` event (role "judge") → the brain's basal ganglia + the context ledger.
"""

from __future__ import annotations

import asyncio
import time
from typing import Any

import httpx

from ..config import Settings, secret
from ..logging_setup import redact
from ..storage import activity


class JudgeUnavailable(Exception):
    pass


class Judge:
    def __init__(self, settings: Settings, db=None, transport: httpx.AsyncBaseTransport | None = None,
                 sync_transport: httpx.BaseTransport | None = None):
        self.settings, self.db = settings, db
        self.cfg = settings.judge
        self._transport, self._sync_transport = transport, sync_transport

    # ------------------------------------------------------------------ availability
    @property
    def available(self) -> bool:
        s = self.settings
        return self.cfg.enabled and not s.public and s.privacy.level != "local" and bool(secret(self.cfg.api_key_env))

    def wants(self, feature: str) -> bool:
        return self.available and bool(getattr(self.cfg, feature, False))

    # ------------------------------------------------------------------ transport
    def _request(self, state: Any, questions: dict) -> tuple[str, dict, dict]:
        url = self.cfg.base_url.rstrip("/") + "/systemone"
        headers = {"Authorization": f"Bearer {secret(self.cfg.api_key_env)}", "Content-Type": "application/json"}
        return url, headers, {"model": self.cfg.model, "state": state, "questions": questions}

    def _handle(self, r: httpx.Response, purpose: str, started: float, n_questions: int) -> dict:
        if r.status_code >= 400:
            detail = r.text[:200]
            raise JudgeUnavailable(f"Jev {r.status_code}: {redact(detail)}")
        data = r.json()
        usage = data.get("usage") or {}
        tin = usage.get("input_tokens", 0)
        cost = round(tin / 1e6 * self.cfg.price_per_mtok, 8)
        db = self.db() if callable(self.db) else self.db
        if db is not None:
            activity(db.conn, "usage", f"Judge: {purpose} ({n_questions} question{'s' if n_questions != 1 else ''})", {
                "role": "judge", "persona": f"jev · {purpose}", "provider": "typesafe", "model": data.get("model", self.cfg.model),
                "tokens_in": tin, "tokens_out": usage.get("output_tokens", 0), "cost_usd": cost,
                "latency_ms": int((time.perf_counter() - started) * 1000), "context": {"parts": {"state + questions": tin}},
            })
        return data.get("answers") or {}

    async def ask(self, state: Any, questions: dict, purpose: str) -> dict:
        if not self.available:
            raise JudgeUnavailable("judge not configured")
        url, headers, body = self._request(state, questions)
        started = time.perf_counter()
        try:
            async with httpx.AsyncClient(transport=self._transport, timeout=self.cfg.timeout_seconds) as c:
                r = await c.post(url, headers=headers, json=body)
        except httpx.HTTPError as exc:
            raise JudgeUnavailable(f"can't reach Jev ({type(exc).__name__})") from exc
        return self._handle(r, purpose, started, len(questions))

    def ask_sync(self, state: Any, questions: dict, purpose: str) -> dict:
        if not self.available:
            raise JudgeUnavailable("judge not configured")
        url, headers, body = self._request(state, questions)
        started = time.perf_counter()
        try:
            with httpx.Client(transport=self._sync_transport, timeout=self.cfg.timeout_seconds) as c:
                r = c.post(url, headers=headers, json=body)
        except httpx.HTTPError as exc:
            raise JudgeUnavailable(f"can't reach Jev ({type(exc).__name__})") from exc
        return self._handle(r, purpose, started, len(questions))

    async def ask_many(self, states: list[Any], questions: dict, purpose: str) -> list[dict | None]:
        """Same questions about several states (one request each, in parallel). Failed items come back as None."""
        async def one(s):
            try:
                return await self.ask(s, questions, purpose)
            except JudgeUnavailable:
                return None
        return list(await asyncio.gather(*(one(s) for s in states)))


def noul(answers: dict | None, key: str) -> float | None:
    a = (answers or {}).get(key) or {}
    v = a.get("noul")
    return float(v) if isinstance(v, (int, float)) else None


def choice(answers: dict | None, key: str) -> tuple[str | None, float]:
    a = (answers or {}).get(key) or {}
    return a.get("choice"), float(a.get("confidence") or 0.0)


__all__ = ["Judge", "JudgeUnavailable", "noul", "choice"]
