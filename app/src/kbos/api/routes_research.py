"""POST /api/research/stream — stateless deep research over SSE (works in public BYOK mode and on Cloud Run).

Events: stage{planning|researching|writing|verifying} · step · tool · source · usage · spec · final_report · error · done
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from ..runtime.research import research_stream
from .auth import Caller, caller
from .sse import sse, stream

router = APIRouter(prefix="/api/research")


class ResearchIn(BaseModel):
    question: str = Field(min_length=3, max_length=5000)
    provider: str | None = Field(default=None, max_length=40)
    persona: str | None = Field(default=None, max_length=60)
    budget_tokens: int = Field(default=60000, ge=2000, le=500_000)


@router.post("/stream")
async def research(body: ResearchIn, request: Request, who: Caller = Depends(caller)):
    svc = request.app.state.services

    async def gen():
        n = 0
        async for ev in research_stream(svc, body.question, provider=body.provider or who.provider, byok_key=who.byok_key,
                                        persona=body.persona, budget_tokens=body.budget_tokens):
            n += 1
            yield sse(ev["type"], ev, id=n)
    return stream(gen())
