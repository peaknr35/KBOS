"""Health, readiness, and settings/provider discovery."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request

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


@router.get("/api/config")
def public_config(request: Request, _: Caller = Depends(caller)) -> dict:
    """What the dashboard needs to render: mode, privacy, providers (never keys)."""
    s = request.app.state.services.settings
    return {
        "mode": s.server.mode,
        "privacy": s.privacy.level,
        "default_provider": s.models.default,
        "providers": list_providers(s),
        "web_search": s.web_allowed,
        "require_spec_approval": s.runtime.require_spec_approval,
    }
