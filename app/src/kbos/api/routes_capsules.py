"""Context capsules (M68): save a snapshot, show it (tagged, paste, CTP), share it read-only, revoke it, promote one item.

Everything needs your session token except `GET /api/capsules/shared/{token}`, where the share token is the key: it
returns the paste text while the share's grant is open and the capsule is active, and 404 otherwise."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from .. import capsules as C
from .auth import Caller, caller, personal_only

router = APIRouter(prefix="/api", dependencies=[Depends(personal_only)])


class CapsuleIn(BaseModel):
    title: str = Field(max_length=200)
    items: list[dict] = Field(max_length=C.MAX_ITEMS)
    scope: str = "global"
    parent: str | None = None
    model: str = ""
    files: list[dict] = Field(default_factory=list, max_length=C.MAX_FILES)


class RevokeIn(BaseModel):
    purge: bool = False


class ShareIn(BaseModel):
    days: int = Field(default=7, ge=1, le=7)
    note: str = Field(default="", max_length=200)


class PromoteIn(BaseModel):
    index: int = Field(ge=0)


def _conn(request: Request):
    return request.app.state.services.db.conn


def _full(conn, cid: str) -> dict:
    c = C.get(conn, cid)
    if not c:
        raise HTTPException(404, f"no capsule {cid}")
    hist = C.history(conn, cid)
    return {"capsule": c, "history": hist, "paste": C.to_paste(c, hist), "ctp": C.to_ctp(c)}


@router.get("/capsules")
def listing(request: Request, _: Caller = Depends(caller), scope: str | None = None, limit: int = 50):
    return C.listing(_conn(request), scope, limit)


@router.post("/capsules")
def save(body: CapsuleIn, request: Request, _: Caller = Depends(caller)):
    try:
        return C.save(_conn(request), body.title, body.items, scope=body.scope, parent=body.parent, tool="dashboard",
                      model=body.model, files=body.files)
    except C.CapsuleError as e:
        raise HTTPException(400, str(e))


@router.get("/capsules/shared/{token}", response_class=PlainTextResponse)
def shared(token: str, request: Request):
    c = C.shared(_conn(request), token)
    if not c:
        raise HTTPException(404, "this link has ended or never existed")
    return C.to_paste(c)


@router.get("/capsules/{cid}")
def show(cid: str, request: Request, _: Caller = Depends(caller)):
    return _full(_conn(request), cid)


@router.post("/capsules/{cid}/revoke")
def revoke(cid: str, body: RevokeIn, request: Request, _: Caller = Depends(caller)):
    if not C.revoke(_conn(request), cid, purge=body.purge):
        raise HTTPException(404, f"no capsule {cid}")
    return {"revoked": cid, "purged": body.purge}


@router.post("/capsules/{cid}/share")
def share(cid: str, body: ShareIn, request: Request, _: Caller = Depends(caller)):
    try:
        token, g = C.share(_conn(request), cid, body.days, body.note)
    except C.CapsuleError as e:
        raise HTTPException(404, str(e))
    return {"token": token, "path": f"/api/capsules/shared/{token}", "grant": g}


@router.post("/capsules/{cid}/promote")
def promote(cid: str, body: PromoteIn, request: Request, _: Caller = Depends(caller)):
    try:
        d = C.promote(request.app.state.services, cid, body.index)
    except C.CapsuleError as e:
        raise HTTPException(400, str(e))
    return {"action": d.action, "memory_id": d.memory_id, "reason": d.reason}
