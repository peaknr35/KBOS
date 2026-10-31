"""The learning loop's review queues (M37–M38): skills promoted from repeated success, owner-model proposals, finished
work and rubric health. Everything here waits for you: nothing is used until approved."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from .auth import Caller, caller, personal_only

router = APIRouter(prefix="/api/learning", dependencies=[Depends(personal_only)])


class Decide(BaseModel):
    approve: bool


def _svc(request: Request):
    return request.app.state.services


@router.get("/skills")
def skills_list(request: Request, status: str | None = None, _: Caller = Depends(caller)):
    from ..memory.procedural import skills
    try:
        return skills.listing(_svc(request).db.conn, status)
    except Exception:  # noqa: BLE001 - before migration 0024
        return []


@router.post("/skills/{skill_id}")
def skills_decide(skill_id: str, body: Decide, request: Request, _: Caller = Depends(caller)):
    from ..memory.procedural import skills
    conn = _svc(request).db.conn
    try:
        return skills.approve(conn, skill_id) if body.approve else skills.retire(conn, skill_id)
    except skills.SkillError as exc:
        raise HTTPException(404, str(exc)) from None


@router.get("/owner-model")
def owner_model(request: Request, _: Caller = Depends(caller)):
    from ..memory.semantic import owner_model as OM
    conn = _svc(request).db.conn
    try:
        return {"model": OM.model(conn), "proposed": OM.changes(conn, "proposed"), "sections": OM.SECTIONS}
    except Exception:  # noqa: BLE001 - before migration 0024
        return {"model": {}, "proposed": [], "sections": OM.SECTIONS}


@router.post("/owner-model/{change_id}")
def owner_model_decide(change_id: str, body: Decide, request: Request, _: Caller = Depends(caller)):
    from ..memory.semantic import owner_model as OM
    try:
        return OM.decide(_svc(request), change_id, body.approve)
    except OM.OwnerModelError as exc:
        raise HTTPException(400, str(exc)) from None


@router.get("/work")
def work_list(request: Request, q: str = "", limit: int = 20, _: Caller = Depends(caller)):
    from ..memory.episodic import work
    svc = _svc(request)
    try:
        return work.similar(svc, q, limit=min(limit, 50)) if q.strip() else work.listing(svc.db.conn, limit=min(limit, 100))
    except Exception:  # noqa: BLE001 - before migration 0023
        return []


@router.get("/rubrics")
def rubrics_health(request: Request, _: Caller = Depends(caller)):
    from ..memory.episodic.work import rubric_health
    try:
        return rubric_health(_svc(request).db.conn)
    except Exception:  # noqa: BLE001 - before migration 0023
        return []
