"""The KBOS Loop (start, list, watch one), saved lessons and objectives, and the Agent Daily Log."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from ..memory.procedural import lessons
from ..runtime import loop
from .auth import Caller, caller, personal_only

router = APIRouter(prefix="/api", dependencies=[Depends(personal_only)])


class LoopIn(BaseModel):
    task: str = Field(min_length=5, max_length=8000)
    done: str = Field(min_length=10, max_length=4000)
    builder: str | None = Field(default=None, max_length=80)
    judge: str | None = Field(default=None, max_length=80)
    pass_score: int | None = Field(default=None, ge=1, le=100)
    max_rounds: int | None = Field(default=None, ge=1, le=10)
    budget_tokens: int | None = Field(default=None, ge=1000, le=2_000_000)
    start: str = Field(default="", max_length=40000)


class LessonIn(BaseModel):
    text: str = Field(min_length=4, max_length=400)
    scope: str = Field(default="all", max_length=80)
    kind: str = Field(default="lesson", pattern="^(lesson|objective)$")


class LessonEdit(BaseModel):
    status: str = Field(pattern="^(active|proposed|retired|done)$")
    text: str | None = Field(default=None, max_length=400)
    test: str | None = Field(default=None, max_length=300)     # what would show the lesson is wrong (M29)


class KeepIn(BaseModel):
    feedback: str = Field(min_length=4, max_length=2000)
    revise: bool = True        # also rewrite the report with it (false = only save the lesson)


def _svc(request: Request):
    return request.app.state.services


@router.post("/loops")
def start_loop(body: LoopIn, request: Request, _: Caller = Depends(caller)):
    try:
        return loop.create_loop(_svc(request), body.task, body.done, builder=body.builder, judge=body.judge,
                                pass_score=body.pass_score, max_rounds=body.max_rounds, budget=body.budget_tokens,
                                start=body.start)
    except loop.LoopError as exc:
        raise HTTPException(400, str(exc))


@router.get("/loops")
def list_loops(request: Request, _: Caller = Depends(caller), limit: int = 30):
    from ..storage import rows
    return rows(_svc(request).db.conn.execute(
        "SELECT id, goal, status, tokens_used, cost_usd, created_at, finished_at FROM runs WHERE kind='loop' "
        "ORDER BY created_at DESC LIMIT ?", (min(limit, 200),)).fetchall())


@router.get("/loops/{run_id}")
def get_loop(run_id: str, request: Request, _: Caller = Depends(caller)):
    d = loop.detail(_svc(request), run_id)
    if d is None:
        raise HTTPException(404, "no such loop")
    return d


@router.get("/loop/models")
def loop_models(request: Request, _: Caller = Depends(caller)):
    """What the builder/judge pickers offer: cheap, default, and every configured provider's own model."""
    s = _svc(request).settings
    out = [{"value": "default", "label": f"default ({loop.resolve(s, 'default')})"}]
    if s.models.cheap:
        out.append({"value": "cheap", "label": f"cheap ({s.models.cheap})"})
    out += [{"value": f"{n}/{p.model}", "label": f"{n}/{p.model}"} for n, p in s.providers.items() if p.model]
    return {"models": out, "builder": s.loop.builder, "judge": s.loop.judge, "pass_score": s.loop.pass_score,
            "max_rounds": s.loop.max_rounds}


# ---------------- lessons and objectives ----------------

@router.get("/lessons")
def list_lessons(request: Request, _: Caller = Depends(caller), kind: str = "lesson", status: str | None = None):
    conn = _svc(request).db.conn
    return {"items": lessons.listing(conn, kind, status), "review": lessons.to_review(conn) if kind == "lesson" else []}


@router.post("/lessons")
def add_lesson(body: LessonIn, request: Request, _: Caller = Depends(caller)):
    try:
        return lessons.add(_svc(request).db.conn, body.text, body.scope, kind=body.kind)
    except lessons.LessonError as exc:
        raise HTTPException(400, str(exc))


@router.put("/lessons/{lesson_id}")
def edit_lesson(lesson_id: str, body: LessonEdit, request: Request, _: Caller = Depends(caller)):
    try:
        return lessons.set_status(_svc(request).db.conn, lesson_id, body.status, body.text, body.test)
    except lessons.LessonError as exc:
        raise HTTPException(404 if str(exc).startswith("no lesson") else 400, str(exc))


@router.post("/runs/{run_id}/keep")
def keep_lesson(run_id: str, body: KeepIn, request: Request, _: Caller = Depends(caller)):
    """"Keep as a lesson" on a finished run: save the feedback as a standing rule (and, by default, revise with it)."""
    from ..runtime import scheduler
    svc = _svc(request)
    run = scheduler.get_run(svc, run_id)
    if not run:
        raise HTTPException(404, "run not found")
    if body.revise:
        try:
            scheduler.revise_run(svc, run_id, body.feedback, keep=True)
        except (LookupError, ValueError) as exc:
            raise HTTPException(409, str(exc))
        return {"kept": True, "revising": True, "scope": scheduler.lesson_scope(run)}
    lessons.add(svc.db.conn, body.feedback, scheduler.lesson_scope(run), source="revise", run_id=run_id)
    return {"kept": True, "revising": False, "scope": scheduler.lesson_scope(run)}


@router.get("/spend")
def spend(request: Request, _: Caller = Depends(caller)):
    """Last 24 h of model spend and the daily cap (Pocket's header)."""
    from .. import budget
    return budget.status(_svc(request))


# ---------------- the daily log ----------------

@router.post("/daily-log")
def daily_log_now(request: Request, _: Caller = Depends(caller), day: str | None = None):
    from ..memory.reports.daily_log import write_daily_log
    return write_daily_log(_svc(request), day)


@router.get("/daily-log")
def daily_log_latest(request: Request, _: Caller = Depends(caller)):
    from ..memory.reports.daily_log import latest
    return latest(_svc(request)) or {}
