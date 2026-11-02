"""Guided troubleshooting API (M58): list playbooks, and assess readings → what's ruled out, the next check, or the cause."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from .auth import Caller, caller, personal_only

router = APIRouter(prefix="/api/playbooks", dependencies=[Depends(personal_only)])


class ReadingsIn(BaseModel):
    readings: dict[str, str] = Field(default_factory=dict)


@router.get("")
def playbooks(request: Request, _: Caller = Depends(caller)):
    from .. import troubleshoot as T
    return [{"id": p.id, "title": p.title, "checks": len(p.questions), "causes": len(p.causes), "problems": p.problems}
            for p in T.available(request.app.state.services.settings).values()]


@router.post("/{playbook}/assess")
def assess(playbook: str, body: ReadingsIn, request: Request, _: Caller = Depends(caller)):
    from .. import troubleshoot as T
    try:
        pb = T.find(request.app.state.services.settings, playbook)
    except T.PlaybookError as exc:
        raise HTTPException(404, str(exc)) from exc
    if pb.problems:
        raise HTTPException(422, "; ".join(pb.problems))
    v = T.verdict(pb, body.readings)
    nxt = pb.questions.get(v["next"]) if v.get("next") else None
    return {**v, "text": T.render(pb, v),
            "next_check": {"id": v["next"], "text": nxt["text"], "answers": {k: a.get("label", k) for k, a in nxt["answers"].items()}}
            if nxt else None}
