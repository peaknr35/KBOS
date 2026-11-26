"""WhatsApp webhook. Not behind the bearer token (Meta can't send it) — protected by the verify token (GET)
and the X-Hub-Signature-256 HMAC (POST) instead. Point Meta's webhook at https://<your-host>/api/integrations/whatsapp/webhook."""

from __future__ import annotations

from fastapi import APIRouter, Header, HTTPException, Query, Request
from fastapi.responses import PlainTextResponse, Response

from ..config import secret
from ..integrations.whatsapp import handle_webhook
from .auth import same_secret

router = APIRouter(prefix="/api/integrations")


@router.get("/whatsapp/webhook")
def verify(request: Request, mode: str = Query(alias="hub.mode", default=""), token: str = Query(alias="hub.verify_token", default=""),
           challenge: str = Query(alias="hub.challenge", default="")):
    s = request.app.state.services.settings
    expected = secret(s.integrations.whatsapp_verify_token_env)
    if s.integrations.whatsapp_enabled and mode == "subscribe" and expected and same_secret(token, expected):
        return PlainTextResponse(challenge)
    raise HTTPException(403, "verification failed")


@router.post("/whatsapp/webhook")
async def receive(request: Request, x_hub_signature_256: str | None = Header(default=None)):
    raw = await request.body()
    status = await handle_webhook(request.app.state.services, raw, x_hub_signature_256)
    return Response(status_code=status)
