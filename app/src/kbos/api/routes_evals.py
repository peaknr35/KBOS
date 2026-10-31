"""Evals from the dashboard: run the suite, list runs, see per-case results and the diff against the previous run."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from ..evals.runner import diff, eval_detail, load_cases, run_evals
from ..storage import rows
from .auth import Caller, caller, personal_only

router = APIRouter(prefix="/api/evals", dependencies=[Depends(personal_only)])


class EvalIn(BaseModel):
    label: str = Field(default="", max_length=100)
    provider: str | None = Field(default=None, max_length=40)
    only: str | None = Field(default=None, max_length=60)


@router.get("/cases")
def cases(_: Caller = Depends(caller)):
    return [{"id": c["id"], "area": c.get("area"), "description": c.get("description", "")} for c in load_cases()]


@router.get("")
def list_evals(request: Request, _: Caller = Depends(caller)):
    import json
    out = rows(request.app.state.services.db.conn.execute("SELECT * FROM eval_runs ORDER BY created_at DESC LIMIT 50").fetchall())
    for r in out:
        r["summary"] = json.loads(r["summary"])
    return out


@router.post("")
async def run(body: EvalIn, request: Request, _: Caller = Depends(caller)):
    return await run_evals(request.app.state.services, label=body.label, provider=body.provider, only=body.only)


@router.get("/scoreboard")
def scoreboard(request: Request, _: Caller = Depends(caller)):
    """M50: pass rate per dollar and output tokens per task per model, real use per role, and the best-value pick."""
    from ..evals import scoreboard as sb
    svc = request.app.state.services
    ev = sb.from_evals(svc.db.conn, settings=svc.settings)
    return {"evals": ev, "usage": sb.from_usage(svc.db.conn), "recommend": sb.recommend(ev)}


@router.get("/{eval_id}")
def detail(eval_id: str, request: Request, _: Caller = Depends(caller)):
    svc = request.app.state.services
    d = eval_detail(svc, eval_id)
    if not d:
        raise HTTPException(404, "eval run not found")
    prev = svc.db.conn.execute("SELECT id FROM eval_runs WHERE created_at < ? ORDER BY created_at DESC LIMIT 1", (d["created_at"],)).fetchone()
    if prev:
        d["diff"] = diff(eval_detail(svc, prev[0]), [{**r, "passed": bool(r["passed"])} for r in d["results"]])
    return d
