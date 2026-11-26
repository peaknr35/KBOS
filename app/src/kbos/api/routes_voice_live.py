"""The cloud realtime voice (M48, voice/live.py): one WebSocket from the dashboard, relayed to Gemini Live.

The browser can't put a token in a WebSocket header, and a token never goes in a URL, so the first message is
{"type": "hello", "token": ...}. A page from another site can't open this socket either: its Origin must be this host.
Then: binary frames = microphone PCM 16 kHz in, KBOS's speech PCM 24 kHz out; JSON frames = events
(heard, turn, stop, spoken, refused, closing, error) and the dashboard's stop / play / end.
"""

from __future__ import annotations

import asyncio
import json
from urllib.parse import urlsplit

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from ..config import secret
from .auth import same_secret

router = APIRouter(prefix="/api/voice")


def _same_origin(ws: WebSocket) -> bool:
    origin = ws.headers.get("origin")
    if not origin:                    # not a browser (kbos tools, tests): the token decides
        return True
    o, host = urlsplit(origin), (ws.headers.get("host") or "").lower()
    if o.netloc.lower() == host:
        return True
    local = {"localhost", "127.0.0.1", "[::1]", "::1"}       # the dev server on another port of this PC
    return (o.hostname or "") in local and host.rsplit(":", 1)[0] in local


@router.websocket("/live")
async def voice_live(ws: WebSocket):
    from ..voice import live
    svc = ws.app.state.services
    await ws.accept()

    async def bye(reason: str, code: int = 1008):
        await ws.send_json({"type": "refused", "reason": reason})
        await ws.close(code)

    if svc.settings.public or not _same_origin(ws):
        return await bye("not allowed from here")
    try:
        hello = json.loads(await asyncio.wait_for(ws.receive_text(), 10))
    except (asyncio.TimeoutError, ValueError, WebSocketDisconnect):
        return await bye("say hello first")
    token = secret(svc.settings.server.api_token_env)
    if token and not same_secret(str(hello.get("token") or ""), token):
        return await bye("missing or invalid API token")
    why = live.refuse(svc)
    if why:
        return await bye(why, 1000)
    try:
        session = live.LiveSession(svc, await live.connect(svc))
        await session.start()
    except Exception as exc:  # noqa: BLE001 - no network, a wrong model id, a bad key
        return await bye(f"couldn't reach Gemini Live: {str(exc)[:200]}", 1011)

    async def send(msg):
        if isinstance(msg, (bytes, bytearray)):
            await ws.send_bytes(bytes(msg))
        else:
            await ws.send_json(msg)

    relay = live.Relay(svc, session, send)
    await ws.send_json({"type": "ready", "model": session.model, "seconds": session.limit_s})
    pump = asyncio.create_task(relay.pump())
    try:
        while not pump.done():
            recv = asyncio.create_task(ws.receive())
            done, _ = await asyncio.wait({recv, pump}, return_when=asyncio.FIRST_COMPLETED)
            if recv not in done:
                recv.cancel()
                break
            m = recv.result()
            if m["type"] == "websocket.disconnect":
                break
            if m.get("bytes") is not None:
                await relay.client(m["bytes"])
            elif m.get("text"):
                try:
                    await relay.client(json.loads(m["text"]))
                except ValueError:
                    pass
    except WebSocketDisconnect:
        pass
    finally:
        pump.cancel()
        await relay.close()
        try:
            await ws.close()
        except RuntimeError:
            pass
