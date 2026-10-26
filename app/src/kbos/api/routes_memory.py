"""Memory API (used by the dashboard, the TS client, and the Obsidian plugin)."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from .auth import Caller, caller, personal_only

router = APIRouter(prefix="/api/memory", dependencies=[Depends(personal_only)])
Kind = Literal["preference", "fact", "commitment", "decision", "note", "thread"]


class RememberIn(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    kind: Kind = "note"
    pinned: bool = False


class ObserveIn(BaseModel):
    text: str = Field(min_length=1, max_length=20000)


class CorrectIn(BaseModel):
    text: str = Field(min_length=1, max_length=5000)


class ResolveIn(BaseModel):
    keep: str
    drop: str


def _mem(request: Request):
    return request.app.state.services.memory


@router.get("")
def list_memories(request: Request, _: Caller = Depends(caller), status: str | None = "active", kind: str | None = None):
    return _mem(request).list(status=status or None, kind=kind)


@router.post("")
def remember(body: RememberIn, request: Request, _: Caller = Depends(caller)):
    return _mem(request).remember(body.text, kind=body.kind, pinned=body.pinned).as_dict()


@router.post("/observe")
def observe(body: ObserveIn, request: Request, _: Caller = Depends(caller)):
    return [d.as_dict() for d in _mem(request).observe(body.text, source=("user", "api"))]


@router.get("/recall")
def recall(q: str, request: Request, _: Caller = Depends(caller), profile: Literal["answer", "act"] = "answer", budget: int = 600):
    p = _mem(request).recall(q, profile=profile, budget_tokens=min(budget, 4000))
    return {"text": p.text, "ids": p.ids, "items": p.items, "tokens": p.tokens}


@router.get("/today")
def today(request: Request, _: Caller = Depends(caller)):
    return _mem(request).today()


@router.get("/skills")
def skills(request: Request, _: Caller = Depends(caller)):
    return _mem(request).skills(approved_only=False)


@router.get("/{memory_id}")
def get(memory_id: str, request: Request, _: Caller = Depends(caller)):
    m = _mem(request)
    item = m.get(memory_id)
    if not item:
        raise HTTPException(404, "memory not found")
    return {**item, "lineage": [x["id"] for x in m.lineage(memory_id)]}


@router.post("/{memory_id}/correct")
def correct(memory_id: str, body: CorrectIn, request: Request, _: Caller = Depends(caller)):
    try:
        return _mem(request).correct(memory_id, body.text).as_dict()
    except KeyError:
        raise HTTPException(404, "memory not found")


@router.post("/{memory_id}/approve")
def approve(memory_id: str, request: Request, _: Caller = Depends(caller)):
    _mem(request).approve(memory_id)
    return {"ok": True}


@router.post("/{memory_id}/pin")
def pin(memory_id: str, request: Request, _: Caller = Depends(caller), pinned: bool = True):
    _mem(request).pin(memory_id, pinned)
    return {"ok": True}


@router.post("/{memory_id}/close")
def close(memory_id: str, request: Request, _: Caller = Depends(caller)):
    _mem(request).close_thread(memory_id)
    return {"ok": True}


@router.post("/resolve")
def resolve(body: ResolveIn, request: Request, _: Caller = Depends(caller)):
    _mem(request).resolve_conflict(body.keep, body.drop)
    return {"ok": True}


@router.delete("/{memory_id}")
def forget(memory_id: str, request: Request, _: Caller = Depends(caller), purge: bool = False):
    _mem(request).forget(memory_id, purge=purge)
    return {"ok": True}
