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
def recall(q: str, request: Request, _: Caller = Depends(caller), profile: Literal["answer", "act"] = "answer", budget: int = 600,
           as_of: str | None = None, as_known: bool = False):
    try:
        p = _mem(request).recall(q, profile=profile, budget_tokens=min(budget, 4000), as_of=as_of, as_known=as_known)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"text": p.text, "ids": p.ids, "items": p.items, "tokens": p.tokens, "disputed": p.disputed}


@router.get("/review")
def review(request: Request, _: Caller = Depends(caller), limit: int = 100):
    """What waits for you: proposals and conflicts, with source and rival (M56)."""
    return _mem(request).review_queue(limit=min(limit, 500))


@router.get("/still-true")
def still_true(request: Request, _: Caller = Depends(caller), limit: int = 50):
    """Facts not confirmed in [memory] confirm_after_days (M60): still true? Confirm, or correct what changed."""
    from ..memory.metamemory.confirm import due
    m = _mem(request)
    return due(m.db.conn, m.settings.memory.confirm_after_days, limit=min(limit, 500))


@router.get("/health")
def health(request: Request, _: Caller = Depends(caller)):
    """Trust health (M60): read-only counts of what weakens trust in memory right now."""
    from ..memory.metamemory.health import report
    m = _mem(request)
    return report(m.db.conn, m.settings.memory.confirm_after_days)


@router.get("/export")
def export(request: Request, _: Caller = Depends(caller), format: Literal["json"] = "json"):
    """Everything memory holds, with sources and history, as one JSON file you own (M60). Markdown: kbos memory export."""
    from fastapi.responses import JSONResponse

    from ..memory.export import to_json
    return JSONResponse(to_json(_mem(request).db.conn),
                        headers={"Content-Disposition": 'attachment; filename="kbos-memory.json"'})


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
    from ..memory.semantic.origins import with_origins
    item["sources"] = with_origins(m.db.conn, item["sources"])        # each source in words, with its link (M60)
    return {**item, "lineage": [x["id"] for x in m.lineage(memory_id)]}


@router.get("/{memory_id}/why")
def why(memory_id: str, request: Request, _: Caller = Depends(caller)):
    """Who said it, where (with a link to the original), and every decision about it since (M56, M60)."""
    w = _mem(request).why(memory_id)
    if w is None:
        raise HTTPException(404, "memory not found")
    return w


@router.post("/{memory_id}/edit")
def edit_and_keep(memory_id: str, body: CorrectIn, request: Request, _: Caller = Depends(caller)):
    """The review inbox's "Edit & keep" (M60): your wording of something waiting for you is kept instead."""
    try:
        return _mem(request).edit_and_approve(memory_id, body.text).as_dict()
    except KeyError:
        raise HTTPException(404, "memory not found")
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/{memory_id}/reject")
def reject(memory_id: str, request: Request, _: Caller = Depends(caller)):
    try:
        _mem(request).reject(memory_id)
    except KeyError:
        raise HTTPException(404, "memory not found")
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"ok": True}


@router.post("/{memory_id}/confirm")
def confirm(memory_id: str, request: Request, _: Caller = Depends(caller)):
    """Still true: resets its confirmation clock (M60)."""
    try:
        _mem(request).confirm(memory_id)
    except KeyError:
        raise HTTPException(404, "memory not found or not in use")
    return {"ok": True}


@router.post("/{memory_id}/correct")
def correct(memory_id: str, body: CorrectIn, request: Request, _: Caller = Depends(caller)):
    try:
        return _mem(request).correct(memory_id, body.text).as_dict()
    except KeyError:
        raise HTTPException(404, "memory not found")


@router.post("/{memory_id}/approve")
def approve(memory_id: str, request: Request, _: Caller = Depends(caller)):
    try:
        _mem(request).approve(memory_id)
    except ValueError as exc:                     # quarantined (M68): it can only be rejected
        raise HTTPException(409, str(exc)) from exc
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
