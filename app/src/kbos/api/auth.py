"""Request auth for both modes (ADR 0003).

personal: Authorization: Bearer <KBOS_API_TOKEN>. If the token env var is empty AND the server is bound to
          127.0.0.1, requests are allowed (single-user laptop). Bound anywhere else with no token = refuse to start.
public:   no server auth; each request may carry X-Provider + X-Provider-Key (BYOK). Keys are kept only
          on the request object for the duration of the call.
"""

from __future__ import annotations

import hmac
from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException, Request

from ..config import Settings, secret


@dataclass
class Caller:
    provider: str | None = None      # X-Provider (optional; falls back to settings default)
    byok_key: str | None = None      # X-Provider-Key — never logged, never stored


LOCAL_NAMES = {"localhost", "127.0.0.1", "::1", "testserver"}


def exposed_names(settings: Settings) -> list[str]:
    """Host names KBOS answers to beyond this machine: a tunnel or proxy domain in allowed_hosts (or "*" = any)."""
    return [h for h in settings.server.allowed_hosts if h.strip().lower() not in LOCAL_NAMES and not h.endswith(".localhost")]


def startup_check(settings: Settings) -> None:
    if settings.public:
        return
    env = settings.server.api_token_env
    if secret(env):
        return
    if settings.server.host not in ("127.0.0.1", "localhost"):
        raise RuntimeError(
            f"KBOS is bound to {settings.server.host} in personal mode without {env}. "
            "Set a token in .env (anyone who can reach this port could read your data)."
        )
    names = exposed_names(settings)
    if names:   # a tunnel forwards to 127.0.0.1, so "bound to localhost" no longer means "only this machine"
        raise RuntimeError(
            f"[server] allowed_hosts lets {', '.join(names)} reach KBOS (a tunnel or proxy) but {env} is not set. "
            f"Anyone with that address could read your whole second brain: set {env} in .env, or remove the host."
        )


def get_settings_dep(request: Request) -> Settings:
    return request.app.state.services.settings


def caller(
    request: Request,
    authorization: str | None = Header(default=None),
    x_provider: str | None = Header(default=None),
    x_provider_key: str | None = Header(default=None),
    settings: Settings = Depends(get_settings_dep),
) -> Caller:
    if not settings.public:
        token = secret(settings.server.api_token_env)
        if token:
            supplied = (authorization or "").removeprefix("Bearer ").strip()
            if not supplied:  # EventSource can't set headers; allow ?token= for SSE GETs
                supplied = request.query_params.get("token", "")
            if not hmac.compare_digest(supplied, token):
                raise HTTPException(401, "missing or invalid API token")
    return Caller(provider=x_provider or None, byok_key=x_provider_key or None)


def personal_only(settings: Settings = Depends(get_settings_dep)) -> None:
    """Endpoints that persist data don't exist in public mode."""
    if settings.public:
        raise HTTPException(404, "not available in public mode (nothing is stored on this server)")


def board_person(
    request: Request,
    authorization: str | None = Header(default=None),
    settings: Settings = Depends(get_settings_dep),
) -> dict:
    """Who is using the shared board: the owner token → you; a person's board token → that person (board routes only:
    the rest of KBOS stays owner-only). No owner token on 127.0.0.1 → you, like every other route."""
    if settings.public:
        raise HTTPException(404, "not available in public mode (nothing is stored on this server)")
    board = request.app.state.services.board
    # header only: a token in the URL leaks into logs, history and Referer headers (the board needs no SSE)
    supplied = (authorization or "").removeprefix("Bearer ").strip()
    token = secret(settings.server.api_token_env)
    if supplied and token and hmac.compare_digest(supplied, token):
        return board.owner()
    if supplied.startswith("kbos_board_"):
        person = board.by_token(supplied)
        if person:
            return person
        raise HTTPException(401, "unknown or revoked board token")
    if not token:
        return board.owner()
    raise HTTPException(401, "missing or invalid API token")
