"""Memory API (used by the dashboard, the TS client, and the Obsidian plugin)."""

from __future__ import annotations

import inspect
import re
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from .auth import Caller, caller, is_owner, personal_only

router = APIRouter(prefix="/api/memory", dependencies=[Depends(personal_only)])
Kind = Literal["preference", "fact", "commitment", "decision", "note", "thread"]


class RememberIn(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    kind: Kind = "note"
    pinned: bool = False
    as_owner: bool = False     # "this is my own word" (the phone's "remember this"): only the owner's credential may say so


class ObserveIn(BaseModel):
    text: str = Field(min_length=1, max_length=20000)
    as_owner: bool = False


class CorrectIn(BaseModel):
    text: str = Field(min_length=1, max_length=5000)
    as_owner: bool = False     # correct: only the owner's credential may say "this is my own word" (see writer)


class ResolveIn(BaseModel):
    keep: str
    drop: str


def _mem(request: Request):
    return request.app.state.services.memory


_CLIENT = re.compile(r"[a-z0-9][a-z0-9._-]{0,39}")


def writer(request: Request, as_owner: bool, owner_source: tuple[str, str]) -> tuple[str, str]:
    """Who a REST memory write is from. Only the owner's word replaces a kept fact, and a script, the Obsidian plugin
    or kbos-memory-js holding the token is not the owner speaking: it is ("app", <X-KBOS-Client or "api">), trusted
    like another AI tool (its replacements wait for your yes). The owner's word is the dashboard (the owner's
    credential + X-KBOS-Client: dashboard + a same-origin browser fetch), or an explicit as_owner=true, which
    only the owner's credential may set."""
    settings = request.app.state.services.settings
    owner = is_owner(request, settings)
    if as_owner:
        if not owner:
            raise HTTPException(403, "as_owner=true needs the owner's API token (or Tailscale login): "
                                     "this credential may only propose memories")
        return owner_source
    client = (request.headers.get("x-kbos-client") or "").strip().lower()
    client = client if _CLIENT.fullmatch(client) else "api"
    if client == "dashboard" and owner and request.headers.get("sec-fetch-site") == "same-origin":
        return owner_source
    return ("app", client)


def _known(request: Request, memory_id: str) -> str:
    """The id, or 404: a write to an id that doesn't exist must not answer ok (M74)."""
    if _mem(request).get(memory_id) is None:
        raise HTTPException(404, f"memory not found: {memory_id}")
    return memory_id


@router.get("")
def list_memories(request: Request, _: Caller = Depends(caller), status: str | None = "active", kind: str | None = None):
    return _mem(request).list(status=status or None, kind=kind)


@router.post("")
def remember(body: RememberIn, request: Request, _: Caller = Depends(caller)):
    source = writer(request, body.as_owner, ("user", "explicit"))
    return _mem(request).remember(body.text, kind=body.kind, pinned=body.pinned, source=source).as_dict()


@router.post("/observe")
def observe(body: ObserveIn, request: Request, _: Caller = Depends(caller)):
    source = writer(request, body.as_owner, ("user", "api"))
    return [d.as_dict() for d in _mem(request).observe(body.text, source=source)]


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
    m = _mem(request)
    kw = {}
    if "source" in inspect.signature(m.correct).parameters:      # who corrected it (M74): a script is not the owner
        kw["source"] = writer(request, body.as_owner, ("user", "correction"))
    try:
        return m.correct(memory_id, body.text, **kw).as_dict()
    except KeyError:
        raise HTTPException(404, "memory not found")
    except ValueError as exc:                    # forgotten or rejected: nothing to correct
        raise HTTPException(400, str(exc)) from exc


@router.post("/{memory_id}/approve")
def approve(memory_id: str, request: Request, _: Caller = Depends(caller)):
    _mem(request).approve(_known(request, memory_id))
    return {"ok": True}


@router.post("/{memory_id}/pin")
def pin(memory_id: str, request: Request, _: Caller = Depends(caller), pinned: bool = True):
    _mem(request).pin(_known(request, memory_id), pinned)
    return {"ok": True}


@router.post("/{memory_id}/close")
def close(memory_id: str, request: Request, _: Caller = Depends(caller)):
    _mem(request).close_thread(_known(request, memory_id))
    return {"ok": True}


@router.post("/resolve")
def resolve(body: ResolveIn, request: Request, _: Caller = Depends(caller)):
    try:
        _mem(request).resolve_conflict(_known(request, body.keep), _known(request, body.drop))
    except KeyError as exc:
        raise HTTPException(404, f"memory not found: {exc.args[0] if exc.args else ''}") from exc
    except ValueError as exc:                    # not a pair that can be resolved (e.g. the same id twice)
        raise HTTPException(400, str(exc)) from exc
    return {"ok": True}


@router.delete("/{memory_id}")
def forget(memory_id: str, request: Request, _: Caller = Depends(caller), purge: bool = False):
    _mem(request).forget(_known(request, memory_id), purge=purge)
    return {"ok": True}
