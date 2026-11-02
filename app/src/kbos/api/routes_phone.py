"""This phone (M63): the iPhone's Shortcuts send captures and syncs here, and pick up suggested reminders. Over the
tailnet door your Tailscale login signs them in (api/remote.py); `[phone] access` decides what is accepted."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from .auth import Caller, caller, personal_only

router = APIRouter(prefix="/api/phone", dependencies=[Depends(personal_only)])


class CaptureIn(BaseModel):
    text: str = Field(default="", max_length=20_000)
    url: str = Field(default="", max_length=2000)
    title: str = Field(default="", max_length=300)


class SyncIn(BaseModel):
    notes: list[dict] | None = Field(default=None, max_length=2000)
    reminders: list[dict] | None = Field(default=None, max_length=2000)
    events: list[dict] | None = Field(default=None, max_length=1000)
    folder: str = Field(default="", max_length=120)
    reminders_list: str = Field(default="", max_length=120)


class AccessIn(BaseModel):
    access: Literal["off", "capture", "sync", "act"]


class MarkIn(BaseModel):
    status: Literal["added", "skipped"]


def _svc(request: Request):
    return request.app.state.services


def _run(fn):
    from ..phone import PhoneOff
    try:
        return fn()
    except PhoneOff as exc:
        raise HTTPException(403, str(exc)) from exc


@router.get("")
def status(request: Request, _: Caller = Depends(caller)):
    from ..phone import status as st
    return st(_svc(request))


@router.post("/access")
def access(body: AccessIn, request: Request, _: Caller = Depends(caller)):
    s = _svc(request).settings
    saved = False
    if s._source is not None:          # only the instance that loaded your settings.toml writes it back (never a test/demo)
        from ..cli.main import _set_setting
        _set_setting("phone", "access", body.access, path=s._source)
        saved = True
    s.phone.access = body.access
    return {"access": body.access, "saved": saved}


@router.post("/capture")
def capture(body: CaptureIn, request: Request, _: Caller = Depends(caller)):
    from ..knowledge.capture import CaptureError
    from ..phone import capture as cap
    try:
        return _run(lambda: cap(_svc(request), body.text, body.url, body.title))
    except CaptureError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/sync")
def sync(body: SyncIn, request: Request, _: Caller = Depends(caller)):
    from ..phone import sync as do
    return _run(lambda: do(_svc(request), body.notes, body.reminders, body.events, body.folder, body.reminders_list))


@router.get("/outbox")
def outbox(request: Request, _: Caller = Depends(caller)):
    from ..phone import outbox as ob
    return _run(lambda: ob(_svc(request)))


@router.post("/outbox/{item_id}")
def mark(item_id: str, body: MarkIn, request: Request, _: Caller = Depends(caller)):
    from ..phone import mark as mk
    _run(lambda: mk(_svc(request), item_id, body.status))
    return {"ok": True}
