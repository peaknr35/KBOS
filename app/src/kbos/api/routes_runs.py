"""Durable runs: create, list, detail, live events (SSE with Last-Event-ID replay), answers, cancel, artifacts, workers."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse
from pydantic import BaseModel, Field

from ..runtime import scheduler
from ..runtime.director import brainstorm
from .auth import Caller, caller, personal_only
from .sse import sse, stream

router = APIRouter(prefix="/api", dependencies=[Depends(personal_only)])


class RunIn(BaseModel):
    goal: str = Field(min_length=3, max_length=5000)
    spec: str | None = Field(default=None, max_length=50_000)
    persona: str = Field(default="researcher", max_length=60)
    provider: str | None = Field(default=None, max_length=40)
    budget_tokens: int | None = Field(default=None, ge=1000, le=2_000_000)


class AnswerIn(BaseModel):
    answer: str = Field(min_length=1, max_length=50_000)
    task_id: str | None = None


class IdeaIn(BaseModel):
    idea: str = Field(min_length=3, max_length=5000)
    provider: str | None = None


@router.post("/brainstorm")
async def brainstorm_spec(body: IdeaIn, request: Request, who: Caller = Depends(caller)):
    svc = request.app.state.services
    return {"spec": await brainstorm(svc, body.idea, provider=body.provider or who.provider)}


@router.post("/runs")
def create(body: RunIn, request: Request, _: Caller = Depends(caller)):
    svc = request.app.state.services
    return scheduler.create_run(svc, body.goal, spec=body.spec, persona=body.persona, provider=body.provider,
                                approved=bool(body.spec), budget_tokens=body.budget_tokens)


@router.get("/runs")
def list_runs(request: Request, _: Caller = Depends(caller), limit: int = 30):
    return scheduler.list_runs(request.app.state.services, limit=min(limit, 200))


@router.get("/runs/{run_id}")
def detail(run_id: str, request: Request, _: Caller = Depends(caller)):
    run = scheduler.run_detail(request.app.state.services, run_id)
    if not run:
        raise HTTPException(404, "run not found")
    return run


@router.get("/runs/{run_id}/events")
async def events(run_id: str, request: Request, _: Caller = Depends(caller),
                 last_event_id: str | None = Header(default=None), after: int = 0):
    """SSE. Reconnects resume from Last-Event-ID (or ?after=); the DB is the source of truth, so nothing is lost."""
    svc = request.app.state.services
    if not scheduler.get_run(svc, run_id):
        raise HTTPException(404, "run not found")
    start = int(last_event_id) if (last_event_id or "").isdigit() else after

    async def gen():
        last, idle = start, 0
        while not await request.is_disconnected():
            batch = svc.events.since(run_id, last)
            for ev in batch:
                last = ev["id"]
                yield sse(ev["type"], ev, id=ev["id"])
            run = scheduler.get_run(svc, run_id)
            if not batch:
                idle += 1
                if run["status"] in ("done", "failed", "canceled") and idle > 2:
                    yield sse("end", {"status": run["status"]})
                    return
                if idle % 30 == 0:
                    yield ": keep-alive\n\n"
            else:
                idle = 0
            await asyncio.sleep(0.5)
    return stream(gen())


@router.post("/runs/{run_id}/answers")
def answer(run_id: str, body: AnswerIn, request: Request, _: Caller = Depends(caller)):
    try:
        return scheduler.answer_task(request.app.state.services, run_id, body.answer, task_id=body.task_id)
    except LookupError as exc:
        raise HTTPException(409, str(exc))


@router.post("/runs/{run_id}/cancel")
def cancel(run_id: str, request: Request, _: Caller = Depends(caller)):
    scheduler.cancel_run(request.app.state.services, run_id)
    return {"ok": True}


@router.post("/tasks/{task_id}/retry")
def retry(task_id: str, request: Request, _: Caller = Depends(caller)):
    try:
        scheduler.retry_task(request.app.state.services, task_id)
    except LookupError:
        raise HTTPException(404, "task not found")
    return {"ok": True}


@router.get("/workers")
def workers(request: Request, _: Caller = Depends(caller)):
    return scheduler.workers_board(request.app.state.services)


@router.get("/artifacts/{art_id}")
def artifact(art_id: str, request: Request, _: Caller = Depends(caller), raw: bool = False):
    store = request.app.state.services.artifacts
    a = store.get(art_id)
    if not a:
        raise HTTPException(404, "artifact not found")
    content = store.read(art_id)
    if a["mime"] == "text/html":
        # Model-written HTML: sandboxed CSP — inline code may run, nothing may be fetched from anywhere.
        return HTMLResponse(content, headers={
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:; font-src data:; sandbox allow-scripts",
            "Content-Disposition": f'inline; filename="{a["title"][:60] or "artifact"}.html"'})
    if raw:
        return PlainTextResponse(content, media_type=a["mime"])
    return {**a, "content": store.read_json(art_id) if a["mime"] == "application/json" else content}
