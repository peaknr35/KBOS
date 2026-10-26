"""Compare mode: one prompt, several models, side by side with timing, tokens, and cost.

Default = one FROZEN evidence packet shared by every model, so differences are the models', not the searches'.
`independent=true` lets each model answer without shared evidence (costs more, compares whole systems).
"""

from __future__ import annotations

import asyncio
import time

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from ..knowledge.answer import SYSTEM
from ..knowledge.evidence import EvidencePacket, add_web
from ..providers import ChatRequest, ProviderError
from .auth import Caller, caller
from .sse import sse, stream

router = APIRouter(prefix="/api")


class Target(BaseModel):
    provider: str = Field(max_length=40)
    model: str | None = Field(default=None, max_length=120)
    key: str | None = Field(default=None, max_length=400)   # BYOK per target (public mode); never stored


class CompareIn(BaseModel):
    prompt: str = Field(min_length=1, max_length=20_000)
    targets: list[Target] = Field(min_length=1, max_length=6)
    independent: bool = False
    use_web: bool = True


@router.post("/compare")
async def compare(body: CompareIn, request: Request, who: Caller = Depends(caller)):
    svc = request.app.state.services
    s = svc.settings
    queue: asyncio.Queue = asyncio.Queue()

    evidence = EvidencePacket()
    if not body.independent:
        if not s.public:
            evidence = svc.knowledge.evidence(body.prompt)
        if not evidence.strong and body.use_web and s.web_allowed:
            from ..tools.web_search import web_search
            try:
                add_web(evidence, await web_search(s, body.prompt, transport=svc.transport))
            except Exception:  # noqa: BLE001
                pass
    system = SYSTEM + ("\n\n" + evidence.render() if not body.independent else "")

    async def one(i: int, t: Target) -> None:
        key = f"{t.provider}:{t.model or ''}#{i}"
        start = time.perf_counter()
        first_token = None
        try:
            llm = svc.provider(t.provider, t.key or (who.byok_key if who.provider == t.provider else None))
            queue.put_nowait(sse("start", {"target": key, "provider": t.provider, "model": t.model or llm.cfg.model}))
            async for ch in llm.stream(ChatRequest(messages=[{"role": "user", "content": body.prompt}], system=system, model=t.model or "")):
                if ch.completion:
                    c = ch.completion
                    queue.put_nowait(sse("result", {"target": key, "text": c.text, "model": c.model, "tokens_in": c.tokens_in,
                                                    "tokens_out": c.tokens_out, "cost_usd": c.cost_usd,
                                                    "latency_ms": int((time.perf_counter() - start) * 1000),
                                                    "first_token_ms": first_token, "citations": evidence.cited(c.text)}))
                else:
                    if first_token is None:
                        first_token = int((time.perf_counter() - start) * 1000)
                    queue.put_nowait(sse("delta", {"target": key, "text": ch.delta}))
        except ProviderError as exc:
            queue.put_nowait(sse("error", {"target": key, "message": str(exc)}))
        except Exception as exc:  # noqa: BLE001 - one broken target must never hang the others
            queue.put_nowait(sse("error", {"target": key, "message": f"{t.provider}: {exc}"}))

    async def gen():
        yield sse("sources", {"items": evidence.to_json(), "frozen": not body.independent})
        jobs = [asyncio.create_task(one(i, t)) for i, t in enumerate(body.targets)]
        pending = set(jobs)
        while pending or not queue.empty():
            try:
                yield await asyncio.wait_for(queue.get(), timeout=0.2)
            except asyncio.TimeoutError:
                pending = {j for j in pending if not j.done()}
        yield sse("done", {})
    return stream(gen())
