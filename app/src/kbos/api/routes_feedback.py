"""Feedback and episodes (M29): 👍 / 👎 / a correction on an answer, and what happened across answers and runs."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from .auth import Caller, caller, personal_only

router = APIRouter(prefix="/api", dependencies=[Depends(personal_only)])


class FeedbackIn(BaseModel):
    verdict: str = Field(pattern="^(good|bad)$")
    correction: str | None = Field(default=None, max_length=4000)
    as_owner: bool = False      # only the owner's credential may set it (routes_memory.writer)


def _svc(request: Request):
    return request.app.state.services


@router.post("/answers/{answer_id}/feedback")
def give_feedback(answer_id: str, body: FeedbackIn, request: Request, _: Caller = Depends(caller)):
    from ..memory.episodic.feedback import FeedbackError, give
    try:
        from .routes_memory import writer   # the dashboard and as_owner are you; a script holding the token proposes
        src = writer(request, body.as_owner, ("correction", answer_id)) if body.correction else None
        return give(_svc(request), answer_id, body.verdict, body.correction, source=src)
    except FeedbackError as exc:
        raise HTTPException(409 if "already" in str(exc) else 404 if "no answer" in str(exc) else 400, str(exc))


@router.get("/episodes")
def list_episodes(request: Request, kind: str | None = None, outcome: str | None = None, limit: int = 50,
                  _: Caller = Depends(caller)):
    from ..memory.episodic import episodes
    return episodes.listing(_svc(request).db.conn, kind, outcome, min(max(limit, 1), 200))


@router.get("/episodes/stats")
def episode_stats(request: Request, days: int = 30, _: Caller = Depends(caller)):
    from ..memory.episodic import episodes
    from ..memory.metamemory.attribution import FIX
    return {**episodes.stats(_svc(request).db.conn, min(max(days, 1), 365)), "fixes": FIX}
