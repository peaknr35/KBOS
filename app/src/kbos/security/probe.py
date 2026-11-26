"""`kbos secure probe` (M43): attack your own KBOS the way Strix would, safely, and prove each finding.

Only ever against this computer (127.0.0.1 / localhost / ::1): any other host is refused, whatever you pass.
1. Static: every API route must depend on `caller` or `board_person` (api/auth.py) unless it's on the public list.
2. Live, GET only: each protected GET without a token must answer 401/403. The proof is the request and the status.
3. Path traversal on the file route, security headers, CORS for a foreign origin.
It never sends POST/PUT/PATCH/DELETE and never prints a response body, so nothing can change or leak.
"""

from __future__ import annotations

import ipaddress
import re
from urllib.parse import urlparse

import httpx

from .audit import Finding

LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}
PUBLIC = {"/healthz", "/readyz", "/api/integrations/whatsapp/webhook",        # open on purpose (api/app.py HOST_EXEMPT, health)
          "/api/tool-gateway/call",         # code mode (M51): a one-time script token per call instead of the API token
          "/api/capsules/shared/{token}"}   # a share link (M68): the 192-bit token is the key, hashed, ≤7 days, revocable
AUTH_DEPS = {"caller", "board_person"}
EVIL_ORIGIN = "https://evil.example"


class ProbeError(ValueError):
    pass


def local_only(base_url: str) -> str:
    host = (urlparse(base_url).hostname or "").lower()
    try:
        is_loop = ipaddress.ip_address(host).is_loopback
    except ValueError:
        is_loop = host in LOCAL_HOSTS
    if not is_loop:
        raise ProbeError(f"refused: the probe only runs against this computer (127.0.0.1), not {host or base_url!r}")
    return base_url.rstrip("/")


def _deps(dependant) -> set[str]:
    out = set()
    for d in dependant.dependencies:
        out.add(getattr(d.call, "__name__", ""))
        out |= _deps(d)
    return out


def api_routes() -> list[dict]:
    """Every route KBOS's routers declare, with whether it requires a login."""
    from fastapi.routing import APIRoute

    from ..api import routes_system
    from ..api.app import _feature_routers
    out = []
    for mod in [routes_system, *_feature_routers()]:
        for r in mod.router.routes:
            if isinstance(r, APIRoute):
                out.append({"path": r.path, "methods": sorted(r.methods - {"HEAD", "OPTIONS"}), "module": mod.__name__.rsplit(".", 1)[-1],
                            "auth": bool(_deps(r.dependant) & AUTH_DEPS)})
    return out


def _f(rule: str, severity: str, where: str, proof: str, why: str, fix: str) -> Finding:
    import hashlib
    return Finding("p" + hashlib.sha1(f"{rule}:{where}".encode()).hexdigest()[:8], rule, severity, where, 0, proof, why, fix)


def static_findings(routes: list[dict]) -> list[Finding]:
    return [_f("route-without-auth", "high", f"{r['module']} {','.join(r['methods'])} {r['path']}", "no caller/board_person dependency",
               "Anyone who can reach the port can call this route.", "Add `_: Caller = Depends(caller)` to the endpoint.")
            for r in routes if not r["auth"] and r["path"] not in PUBLIC]


def _sample(path: str) -> str:
    return re.sub(r"\{[^}]+\}", "probe", path)


def live_findings(base_url: str, routes: list[dict], token: str | None, timeout: float = 8.0) -> tuple[list[Finding], dict]:
    base = local_only(base_url)
    found, stats = [], {"requests": 0, "protected_gets": 0}
    unclear: list[str] = []
    if not token:
        found.append(_f("no-api-token", "high", "KBOS_API_TOKEN", "no token is set",
                        "With no token every route on 127.0.0.1 is open to any program on this computer.",
                        "Set KBOS_API_TOKEN in .env (kbos install) and restart."))
    # trust_env=False: never through a proxy from the environment (it would see the token on the traversal check)
    with httpx.Client(base_url=base, timeout=timeout, follow_redirects=False, trust_env=False) as c:
        def get(path, **kw):
            stats["requests"] += 1
            return c.get(path, **kw)
        for r in routes:
            if "GET" not in r["methods"] or not r["auth"] or "{" in r["path"] and r["path"].count("{") > 1:
                continue
            stats["protected_gets"] += 1
            try:
                res = get(_sample(r["path"]))
            except httpx.HTTPError as exc:
                raise ProbeError(f"KBOS isn't answering at {base}: {exc}") from exc
            if not token or res.status_code in (401, 403):
                continue
            if res.status_code < 400:                  # 2xx / 3xx: the route really answered without the token
                found.append(_f("open-without-token", "high", f"GET {r['path']}", f"GET {_sample(r['path'])} without a token → {res.status_code}",
                                "This route answered without the API token.", "Check the route's Depends(caller) and the auth middleware."))
            else:                                      # 404 / 422 / 429 / 5xx: can't tell whether auth ran first
                unclear.append(f"{_sample(r['path'])} → {res.status_code}")
        if token:
            res = get("/api/files/..%2F..%2Fpyproject.toml", headers={"Authorization": f"Bearer {token}"})
            if res.status_code == 200 and "[project]" in res.text:
                found.append(_f("path-traversal", "high", "GET /api/files/{file_id}", "../../pyproject.toml → 200 with the file",
                                "A file id can walk out of the files folder.", "Look files up by id only; never join the id into a path."))
        if unclear:
            found.append(_f("inconclusive", "low", f"{len(unclear)} route(s)", "; ".join(unclear[:12]),
                            "These answered with an error instead of 401, so the probe can't tell whether they check the token.",
                            "Re-run the probe in a minute (429 = rate limit), or open the route's code and check Depends(caller)."))
        res = get("/healthz", headers={"Origin": EVIL_ORIGIN})
        if res.headers.get("access-control-allow-origin") in ("*", EVIL_ORIGIN):
            found.append(_f("cors-open", "medium", "CORS", f"Origin {EVIL_ORIGIN} → allow-origin {res.headers.get('access-control-allow-origin')}",
                            "Any website can call KBOS from your browser.", "List the exact origins allowed."))
        page = get("/")
        missing = [h for h in ("x-content-type-options", "x-frame-options", "content-security-policy", "referrer-policy")
                   if h not in {k.lower() for k in page.headers}]
        if missing:
            found.append(_f("security-headers", "low", "GET /", "missing: " + ", ".join(missing),
                            "Browsers get fewer guard rails against clickjacking, sniffing and leaky referrers.",
                            "Add the headers in a small middleware in api/app.py."))
    return found, stats


def probe(base_url: str, token: str | None) -> tuple[list[Finding], dict]:
    local_only(base_url)
    routes = api_routes()
    live, stats = live_findings(base_url, routes, token)
    stats["routes"] = len(routes)
    return static_findings(routes) + live, stats
