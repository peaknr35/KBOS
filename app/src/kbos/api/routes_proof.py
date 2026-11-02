"""Proof API (M57): approved answers and time-saved timings, for the dashboard. Only a person reaches these routes
(the token-checked API, personal mode only); no agent tool or MCP tool approves an answer or records a time."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from .auth import Caller, caller, personal_only

router = APIRouter(prefix="/api", dependencies=[Depends(personal_only)])


def _conn(request: Request):
    return request.app.state.services.db.conn


class AnswerIn(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    answer: str = Field(min_length=1, max_length=20000)


@router.get("/answers")
def list_answers(request: Request, _: Caller = Depends(caller), status: str | None = None):
    from ..knowledge import approved
    return approved.listing(_conn(request), status)


@router.post("/answers")
def add_answer(body: AnswerIn, request: Request, _: Caller = Depends(caller)):
    """Write the official answer yourself: approved at once (you are the one writing it)."""
    from ..knowledge import approved
    item = approved.propose(_conn(request), body.question, body.answer)
    return approved.approve(_conn(request), item["id"])


@router.post("/answers/from/{answer_id}")
def answer_from_chat(answer_id: str, request: Request, _: Caller = Depends(caller)):
    """"Make this the official answer" on a chat answer: approved with its sources."""
    from ..knowledge import approved
    try:
        item = approved.from_answer(_conn(request), answer_id)
    except KeyError as exc:
        raise HTTPException(404, str(exc)) from exc
    return approved.approve(_conn(request), item["id"])


class TimingIn(BaseModel):
    label: str = Field(min_length=1, max_length=300)
    mode: Literal["baseline", "assisted"] = "assisted"
    minutes: float | None = Field(default=None, gt=0, le=100000)   # given = a time you measured yourself
    recurred: bool | None = None


@router.get("/timings")
def timings(request: Request, _: Caller = Depends(caller)):
    from ..proof import timing
    conn = _conn(request)
    r = timing.report(conn)
    return {"report": r, "summary": timing.summary_line(r), "timings": timing.listing(conn)}


@router.post("/timings")
def timing_start(body: TimingIn, request: Request, _: Caller = Depends(caller)):
    from ..proof import timing
    if body.minutes is not None:
        return timing.add(_conn(request), body.label, body.minutes, body.mode, body.recurred)
    return timing.start(_conn(request), body.label, body.mode)


@router.post("/timings/{tid}/stop")
def timing_stop(tid: str, request: Request, _: Caller = Depends(caller), recurred: bool | None = None):
    from ..proof import timing
    try:
        return timing.stop(_conn(request), tid, recurred)
    except (KeyError, ValueError) as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/answers/{aid}/{action}")
def decide_answer(aid: str, action: Literal["approve", "retire"], request: Request, _: Caller = Depends(caller)):
    from ..knowledge import approved
    if approved.get(_conn(request), aid) is None:
        raise HTTPException(404, "no such answer")
    if action == "approve":
        return approved.approve(_conn(request), aid)
    approved.retire(_conn(request), aid)
    return {"retired": aid}
