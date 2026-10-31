"""Talk to KBOS (M48, voice/): one spoken (or typed) turn, the playback receipt, explicit cancel, and what's ready."""

from __future__ import annotations

import asyncio
import base64

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel

from .auth import Caller, caller, personal_only

router = APIRouter(prefix="/api/voice", dependencies=[Depends(personal_only)])


class Receipt(BaseModel):
    task_id: str
    version: int


def _svc(request: Request):
    return request.app.state.services


@router.get("")
def voice_state(request: Request, _: Caller = Depends(caller)):
    from ..voice import ledger as L
    from ..voice.speech import available
    s = _svc(request)
    v = s.settings.voice
    try:
        live, ready = L.live(s.db.conn), L.deliverable(s.db.conn)
    except Exception:  # noqa: BLE001 - database from before migration 0030
        live, ready = [], []
    import time
    beat = getattr(request.app.state, "voice_listening", None)
    from ..voice.live import refuse
    why = refuse(s) if v.engine == "gemini_live" else None
    return {"on": v.on, "engine": v.engine, "speech": available(), "live": live, "ready": ready,
            "listening": beat is not None and time.monotonic() - beat < 60,
            "realtime": {"ready": v.engine == "gemini_live" and not why, "why": why, "model": v.live_model}}


@router.post("/turn")
async def voice_turn(request: Request, audio: UploadFile | None = File(None), text: str = Form(""),
                     channel: str = Form("web"), _: Caller = Depends(caller)):
    """Audio (webm/ogg/wav) or text → one checked turn. The reply comes back as text and, when Kokoro is installed,
    as WAV audio (base64); otherwise the dashboard speaks it with the browser's own voice."""
    from ..voice import speech
    from ..voice.turn import turn
    s = _svc(request)
    if not s.settings.voice.on:
        raise HTTPException(404, "voice is off ([voice] on = false)")
    if audio is not None:
        data = await audio.read()
        suffix = "." + (audio.filename or "a.webm").rsplit(".", 1)[-1][:5]
        try:
            text = await asyncio.to_thread(speech.transcribe, s, data, suffix)
        except speech.SpeechUnavailable as exc:
            raise HTTPException(503, str(exc))
    out = await turn(s, text, channel if channel in ("web", "wake") else "web")
    wav = await asyncio.to_thread(speech.synthesize, s, out["speak"]) if out["speak"] else None
    out["audio"] = base64.b64encode(wav).decode() if wav else None
    return out


@router.post("/played")
def voice_played(body: Receipt, request: Request, _: Caller = Depends(caller)):
    """The playback receipt: it played in full. Refused for a version that was replaced meanwhile."""
    from ..voice import ledger as L
    return {"delivered": L.played(_svc(request).db.conn, body.task_id, body.version)}


@router.post("/cancel")
def voice_cancel(body: Receipt, request: Request, _: Caller = Depends(caller)):
    """Cancel one task version from the screen (the same check as a spoken "cancel that")."""
    from ..voice import ledger as L
    from ..voice.turn import _cancel
    s = _svc(request)
    op = L.check(s.db.conn, L.Op("cancel", body.task_id, body.version, "cancel (button)", "tap"))
    if op.op == "none":
        raise HTTPException(409, op.note)
    reply = _cancel(s, op)
    L.log_turn(s.db.conn, op, reply, "web")
    return {"reply": reply}


class Listening(BaseModel):
    on: bool = True


@router.post("/listening")
def voice_listening(body: Listening, request: Request, _: Caller = Depends(caller)):
    """`kbos listen` says it's running (every 20 s), so the dashboard can show that the PC is listening."""
    import time
    request.app.state.voice_listening = time.monotonic() if body.on else None
    return {"ok": True}


@router.post("/stop")
def voice_stop(request: Request, _: Caller = Depends(caller)):
    """Stop speaking everywhere (dashboard tabs and the wake-word listener hear it on the activity stream).
    Never cancels work."""
    from ..storage import activity
    activity(_svc(request).db.conn, "voice", "stop speaking", {"op": "stop"})
    return {"stopped": True}
