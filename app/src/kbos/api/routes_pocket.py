"""The phone (M33): pairing by QR code and quick capture (the Capture box, and the PWA share target)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from .auth import Caller, caller, personal_only

router = APIRouter(dependencies=[Depends(personal_only)])


class CaptureIn(BaseModel):
    text: str = Field(default="", max_length=20_000)
    url: str = Field(default="", max_length=2000)
    title: str = Field(default="", max_length=300)


def _svc(request: Request):
    return request.app.state.services


@router.get("/api/pocket/pair")
def pair(request: Request, _: Caller = Depends(caller)):
    """Your phone's address as a QR code: the tailnet address only, never a token (your Tailscale login signs you in)."""
    from ..cli.remote import pocket_url, qr_cells
    url = pocket_url(_svc(request).settings)
    if not url:
        raise HTTPException(404, "the phone door is off: run `kbos remote tailscale` first")
    return {"url": url, "cells": qr_cells(url)}


@router.post("/api/pocket/capture")
def capture_json(body: CaptureIn, request: Request, _: Caller = Depends(caller)):
    from ..knowledge.capture import CaptureError, capture
    try:
        return capture(_svc(request), body.text, body.url, body.title)
    except CaptureError as exc:
        raise HTTPException(400, str(exc))


@router.post("/pocket/share")
def share_target(request: Request, title: str = Form(default=""), text: str = Form(default=""), url: str = Form(default=""),
                 _: Caller = Depends(caller)):
    """Android / iOS "Share → KBOS" (manifest share_target, POST so nothing shared lands in a URL or a log)."""
    from ..knowledge.capture import CaptureError, capture
    try:
        r = capture(_svc(request), text, url, title)
        return RedirectResponse(f"/pocket?captured={r['saved_as']}", status_code=303)
    except CaptureError:
        return RedirectResponse("/pocket?captured=nothing", status_code=303)
