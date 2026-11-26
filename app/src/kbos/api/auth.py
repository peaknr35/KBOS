"""Request auth for both modes (ADR 0003).

personal: Authorization: Bearer <KBOS_API_TOKEN>. If the token env var is empty AND the server is bound to
          127.0.0.1, requests are allowed (single-user laptop). Bound anywhere else with no token = refuse to start.
public:   no server auth; each request may carry X-Provider + X-Provider-Key (BYOK). Keys are kept only
          on the request object for the duration of the call.
"""

from __future__ import annotations

import hashlib
import hmac
import time
from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException, Request

from ..config import Settings, secret


@dataclass
class Caller:
    provider: str | None = None      # X-Provider (optional; falls back to settings default)
    byok_key: str | None = None      # X-Provider-Key — never logged, never stored


def same_secret(supplied: str, expected: str) -> bool:
    """Constant-time compare as bytes: `hmac.compare_digest` raises on non-ASCII str (a junk token = 401, not 500)."""
    return hmac.compare_digest(str(supplied).encode("utf-8", "surrogatepass"), str(expected).encode("utf-8", "surrogatepass"))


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


LINK_TTL = 600
_used_links: dict[str, float] = {}       # signature → expiry: a signed link works once


def _link_sig(token: str, path: str, exp: str) -> str:
    return hmac.new(token.encode(), f"{path}|{exp}".encode(), hashlib.sha256).hexdigest()


def sign_link(token: str, path: str, ttl: int = LINK_TTL) -> str:
    """A URL for one GET path that the browser can load without the token in it (HMAC of path + expiry)."""
    exp = str(int(time.time()) + ttl)
    base, _, query = path.partition("?")
    sep = "&" if query else "?"
    return f"{path}{sep}exp={exp}&sig={_link_sig(token, base, exp)}"


def verify_link(token: str, path: str, exp: str, sig: str) -> bool:
    now_s = time.time()
    for s, e in list(_used_links.items()):     # forget spent links once they would have expired anyway
        if e < now_s:
            _used_links.pop(s, None)
    if not exp.isdigit() or int(exp) < now_s or sig in _used_links:
        return False
    if not same_secret(sig, _link_sig(token, path, exp)):
        return False
    _used_links[sig] = float(exp)
    return True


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
        from .remote import on_remote_port, tailnet_owner
        if on_remote_port(request, settings):        # the tailnet door (api/remote.py): your Tailscale login, nothing else
            if tailnet_owner(request, settings):
                return Caller(provider=x_provider or None, byok_key=x_provider_key or None)
            raise HTTPException(401, "this address only answers to the owner's Tailscale login")
        token = secret(settings.server.api_token_env)
        if token:
            supplied = (authorization or "").removeprefix("Bearer ").strip()
            # Never a token in a URL (it lands in logs, history, Referer). Things the browser loads by itself (an iframe,
            # a download) use a signed link instead: /api/link → ?sig=&exp=, for that one path, once, for 10 minutes.
            if not supplied and request.method == "GET" and request.query_params.get("sig"):
                if verify_link(token, request.url.path, request.query_params.get("exp", ""), request.query_params.get("sig", "")):
                    return Caller(provider=x_provider or None, byok_key=x_provider_key or None)
                raise HTTPException(401, "this link expired or was already used: open it again from the dashboard")
            if not same_secret(supplied, token):
                raise HTTPException(401, "missing or invalid API token")
    return Caller(provider=x_provider or None, byok_key=x_provider_key or None)


def is_owner(request: Request, settings: Settings) -> bool:
    """Is this request the owner's own credential: the owner API token, the owner's Tailscale login on the phone
    door, or no token set on a 127.0.0.1 laptop (single user)? A signed link or any other token is not."""
    if settings.public:
        return False
    from .remote import on_remote_port, tailnet_owner
    if on_remote_port(request, settings):
        return tailnet_owner(request, settings)
    token = secret(settings.server.api_token_env)
    if not token:
        return True
    supplied = (request.headers.get("authorization") or "").removeprefix("Bearer ").strip()
    return bool(supplied) and same_secret(supplied, token)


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
    from .remote import on_remote_port, tailnet_owner
    if on_remote_port(request, settings):
        if tailnet_owner(request, settings):
            return board.owner()
        raise HTTPException(401, "this address only answers to the owner's Tailscale login")
    # header only: a token in the URL leaks into logs, history and Referer headers (the board needs no SSE)
    supplied = (authorization or "").removeprefix("Bearer ").strip()
    token = secret(settings.server.api_token_env)
    if supplied and token and same_secret(supplied, token):
        return board.owner()
    if supplied.startswith("kbos_board_"):
        person = board.by_token(supplied)
        if person:
            return person
        raise HTTPException(401, "unknown or revoked board token")
    if not token:
        return board.owner()
    raise HTTPException(401, "missing or invalid API token")
