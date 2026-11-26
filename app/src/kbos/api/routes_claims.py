"""Claims (statements >= 2 independent memories agree on), versioned releases, insights, and memory trust."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from ..memory.semantic import claims
from ..storage import rows
from .auth import Caller, caller, personal_only

router = APIRouter(prefix="/api", dependencies=[Depends(personal_only)])


class StatusIn(BaseModel):
    status: str  # approved | rejected | needs_review


class TrustIn(BaseModel):
    trust: str = "high"


def _svc(request: Request):
    return request.app.state.services


@router.get("/claims")
def list_claims(request: Request, _: Caller = Depends(caller), status: str | None = None):
    return claims.list_claims(_svc(request).db.conn, status=status)


@router.post("/claims/build")
def build(request: Request, _: Caller = Depends(caller)):
    return _svc(request).memory.build_claims()


@router.post("/claims/{claim_id}")
def set_status(claim_id: str, body: StatusIn, request: Request, _: Caller = Depends(caller)):
    try:
        c = claims.set_status(_svc(request).db.conn, claim_id, body.status)
    except ValueError:
        raise HTTPException(400, "status must be approved, rejected or needs_review")
    if not c:
        raise HTTPException(404, "no such claim")
    claims.publish(_svc(request).db.conn, note=f"claim {body.status} by you")
    return c


@router.get("/releases")
def releases(request: Request, _: Caller = Depends(caller)):
    conn = _svc(request).db.conn
    return {"active": claims.active_release(conn), "versions": claims.list_releases(conn)}


@router.post("/releases/publish")
def publish(request: Request, _: Caller = Depends(caller)):
    return claims.publish(_svc(request).db.conn, note="published by you")


@router.post("/releases/{version}/activate")
def activate(version: int, request: Request, _: Caller = Depends(caller)):
    try:
        return claims.activate(_svc(request).db.conn, version)
    except KeyError:
        raise HTTPException(404, "no such release")


@router.post("/releases/rollback")
def rollback(request: Request, _: Caller = Depends(caller)):
    try:
        return claims.rollback(_svc(request).db.conn)
    except KeyError as exc:
        raise HTTPException(409, str(exc.args[0]))


@router.get("/insights")
def insights(request: Request, _: Caller = Depends(caller), status: str | None = None, limit: int = 50):
    q, p = "SELECT * FROM insights WHERE status != 'dismissed'", []
    if status:
        q, p = "SELECT * FROM insights WHERE status = ?", [status]
    return rows(_svc(request).db.conn.execute(q + " ORDER BY id DESC LIMIT ?", p + [min(limit, 500)]).fetchall(), ("memory_ids",))


@router.post("/insights/{insight_id}")
def insight_status(insight_id: int, body: StatusIn, request: Request, _: Caller = Depends(caller)):
    if body.status not in ("seen", "dismissed", "new"):
        raise HTTPException(400, "status must be seen, dismissed or new")
    from ..storage import now
    _svc(request).db.conn.execute("UPDATE insights SET status=?, updated_at=? WHERE id=?", (body.status, now(), insight_id))
    return {"ok": True}


@router.post("/memory-trust/{memory_id}")
def set_trust(memory_id: str, body: TrustIn, request: Request, _: Caller = Depends(caller)):
    if _svc(request).memory.get(memory_id) is None:
        raise HTTPException(404, f"memory not found: {memory_id}")
    try:
        _svc(request).memory.set_trust(memory_id, body.trust)
    except ValueError:
        raise HTTPException(400, "trust must be high, medium or low")
    return _svc(request).memory.get(memory_id)
