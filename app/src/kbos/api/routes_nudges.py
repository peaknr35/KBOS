"""What KBOS said on its own (M47, proactive/): the nudges on the home screen, and your answer to each."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from .auth import Caller, caller, personal_only

router = APIRouter(prefix="/api/nudges", dependencies=[Depends(personal_only)])


class Answer(BaseModel):
    answer: str                   # do | done | later | less | always
    index: int = 0                # which action, for do / always


def _svc(request: Request):
    return request.app.state.services


@router.get("")
def nudges(request: Request, _: Caller = Depends(caller)):
    from ..proactive import listing
    s = _svc(request)
    try:
        shown = listing(s.db.conn)
        held = s.db.conn.execute("SELECT COUNT(*) FROM nudges WHERE status='held'").fetchone()[0]
    except Exception:  # noqa: BLE001 - database from before migration 0029
        shown, held = [], 0
    p = s.settings.proactive
    return {"nudges": shown, "held": held, "on": p.on, "mode": p.mode, "digests": [t for t in (p.morning, p.evening) if t]}


@router.post("/run")
def run_pass(request: Request, _: Caller = Depends(caller)):
    """One pass now (the loop runs every minute on its own)."""
    from ..proactive import pass_once
    return pass_once(_svc(request))


@router.post("/{nudge_id}")
def answer(nudge_id: int, body: Answer, request: Request, _: Caller = Depends(caller)):
    from ..proactive import NudgeError, act
    try:
        return act(_svc(request), nudge_id, body.answer, body.index)
    except NudgeError as exc:
        raise HTTPException(404 if str(exc).startswith("no nudge") else 400, str(exc))
