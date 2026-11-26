"""Health, readiness, and settings/provider discovery."""

from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from .. import __version__
from ..providers import list_providers
from .auth import Caller, caller

router = APIRouter()


@router.get("/healthz")
def healthz() -> dict:
    """Liveness: the process is up. No auth, no dependencies (Cloud Run / compose healthcheck)."""
    return {"ok": True, "version": __version__}


@router.get("/readyz")
def readyz(request: Request) -> dict:
    """Readiness: settings load and (personal mode) the database answers."""
    svc = request.app.state.services
    checks = {"settings": True}
    if not svc.settings.public:
        try:
            svc.db.conn.execute("SELECT 1").fetchone()
            checks["database"] = True
        except Exception:  # noqa: BLE001 - report, don't crash
            checks["database"] = False
    return {"ok": all(checks.values()), "mode": svc.settings.server.mode, "checks": checks}


@router.get("/metrics", include_in_schema=False)
def metrics(request: Request, minutes: int = 60, _: Caller = Depends(caller)):
    """Prometheus text format for the last hour: requests, errors, latency, model calls/tokens/cost, queue, cache,
    router, sleep. Owner token only (a board token gets 401)."""
    from fastapi.responses import PlainTextResponse
    from ..observability import metrics as compute
    svc = request.app.state.services
    if svc.settings.public:
        raise HTTPException(404, "not available in public mode")
    return PlainTextResponse(compute(svc.db.conn, max(1, min(minutes, 24 * 60))), media_type="text/plain; version=0.0.4")


class LinkIn(BaseModel):
    path: str


@router.post("/api/link")
def link(body: LinkIn, request: Request, _: Caller = Depends(caller)) -> dict:
    """A link the browser can open by itself (an HTML report in an iframe, a download) without the API token in the
    URL: valid for that one path, once, for 10 minutes. No token configured (localhost) = the plain path."""
    from ..config import secret
    from .auth import sign_link
    path = body.path.strip()
    if not path.startswith("/api/") or path.startswith("/api/link") or ".." in path:
        raise HTTPException(400, "only /api/ paths can be linked")
    token = secret(request.app.state.services.settings.server.api_token_env)
    return {"url": sign_link(token, path) if token else path}


@router.get("/api/config")
def public_config(request: Request, _: Caller = Depends(caller)) -> dict:
    """What the dashboard needs to render: mode, privacy, providers (never keys)."""
    from ..privacy import notice
    s = request.app.state.services.settings
    return {
        "mode": s.server.mode,
        "privacy": s.privacy.level,
        "default_provider": s.models.default,
        "providers": list_providers(s),
        "web_search": s.web_allowed,
        "require_spec_approval": s.runtime.require_spec_approval,
        "privacy_notice": notice(s),          # what leaves this computer, in plain words (M60)
        "brand": _brand(s.assistant),         # whose dashboard this is: a client's name and colour, or KBOS
    }


def _brand(a) -> dict:
    """The [assistant] name, organisation and accent the dashboard shows. The colour must be a plain hex value.
    A client's pitch and standouts (up to three) are added only when set, so plain KBOS sends what it always did."""
    accent = a.accent.strip()
    out = {"name": a.name, "organization": a.organization,
           "accent": accent if re.fullmatch(r"#[0-9a-fA-F]{6}", accent) else ""}
    if a.pitch.strip():
        out["pitch"] = a.pitch.strip()[:240]
    if standouts := [x.strip()[:120] for x in a.standouts if x.strip()][:3]:
        out["standouts"] = standouts
    if examples := [x.strip()[:160] for x in a.examples if x.strip()][:4]:
        out["examples"] = examples
    return out
