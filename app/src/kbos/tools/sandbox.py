"""Client for the sandbox container (app/sandbox/server.py). The API/worker never execute model code themselves."""

from __future__ import annotations

import httpx


class SandboxUnavailable(Exception):
    pass


async def run_code(svc, code: str, timeout: int = 10) -> dict:
    url = svc.settings.sandbox.url
    if not url:
        raise SandboxUnavailable("sandbox not configured ([sandbox] url)")
    from urllib.parse import urlparse

    from ..privacy import outbound
    host = (urlparse(url).hostname or "").lower()
    if host not in ("localhost", "127.0.0.1", "::1", "sandbox") and (why := outbound(svc.settings, "sandbox")):
        raise SandboxUnavailable(f"the sandbox at {host} is on another machine and {why}")   # M68
    timeout = max(1, min(timeout, svc.settings.sandbox.timeout_seconds))
    try:
        async with httpx.AsyncClient(transport=svc.transport, timeout=timeout + 5) as c:
            r = await c.post(url.rstrip("/") + "/run", json={"language": "python", "code": code, "timeout": timeout})
    except httpx.HTTPError as exc:
        raise SandboxUnavailable(f"sandbox unreachable at {url}: {exc}") from exc
    if r.status_code != 200:
        raise SandboxUnavailable(r.json().get("error", r.text) if r.headers.get("content-type", "").startswith("application/json") else r.text)
    return r.json()
