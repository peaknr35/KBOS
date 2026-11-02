"""Standing questions per project (M66): list, add, refresh (a proposal), approve. Only you approve."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from ..memory.semantic import standing
from .auth import Caller, caller, personal_only

router = APIRouter(prefix="/api", dependencies=[Depends(personal_only)])


class QuestionIn(BaseModel):
    question: str
    scope: str = "global"


def _svc(request: Request):
    return request.app.state.services


@router.get("/standing")
def list_questions(request: Request, _: Caller = Depends(caller), scope: str | None = None):
    return standing.list_questions(_svc(request).db.conn, scope)


@router.post("/standing")
def add(body: QuestionIn, request: Request, _: Caller = Depends(caller)):
    try:
        return standing.add(_svc(request).db.conn, body.scope, body.question)
    except ValueError as e:
        raise HTTPException(400, str(e))


@router.post("/standing/{sid}/{action}")
def act(sid: str, action: str, request: Request, _: Caller = Depends(caller)):
    svc = _svc(request)
    try:
        if action == "refresh":
            return standing.propose_refresh(svc, sid)
        if action == "approve":
            return standing.approve(svc.db.conn, sid)
    except KeyError:
        raise HTTPException(404, "no such standing question")
    except ValueError as e:
        raise HTTPException(400, str(e))
    raise HTTPException(400, "action is refresh or approve")
