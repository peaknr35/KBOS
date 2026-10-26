"""`kbos brainstorm` / POST /api/brainstorm: rough idea → short spec markdown (an edit surface), no run created."""

from __future__ import annotations

from .ctx import TaskCtx
from .personas import get_persona
from .roles import run_director


async def brainstorm(svc, idea: str, provider: str | None = None, byok_key: str | None = None) -> str:
    ctx = TaskCtx(svc=svc, run={"id": None, "goal": idea, "budget_tokens": 20000}, task={"id": None, "role": "director", "input": {"goal": idea}},
                  persona=get_persona(None, "director"), provider_name=provider, byok_key=byok_key, ephemeral=True)
    out = await run_director(ctx)
    return out["spec_md"]
