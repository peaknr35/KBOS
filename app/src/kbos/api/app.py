"""FastAPI application factory. Run with `kbos serve` or `uvicorn --factory kbos.api.app:create_app`."""

from __future__ import annotations

import logging
import re
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .. import __version__
from ..paths import WEB_DIST as _WEB_DIST
from ..logging_setup import setup_logging
from ..providers import ProviderError
from ..services import Services
from .auth import startup_check

log = logging.getLogger("kbos.api")
WEB_DIST = _WEB_DIST


# Everything the dashboard loads comes from KBOS itself; inline styles stay allowed (React style props need them).
# A dashboard pointed at a *different* KBOS server (Settings → server URL) is blocked by connect-src: use that server's
# own dashboard instead.
CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self' data:; media-src 'self' data: blob:; "
       "connect-src 'self'; frame-src 'self'; worker-src 'self'; manifest-src 'self'; object-src 'none'; base-uri 'self'; "
       "frame-ancestors 'self'; form-action 'self'")
HOST_EXEMPT = ("/api/integrations/whatsapp/webhook",   # reached through a tunnel; Meta signs every call
               "/api/tool-gateway/call")              # code mode: the sandbox calls as http://api:8787; a script token guards it


def _trusted_hosts(app: FastAPI, server) -> None:
    """Second lock behind the API token: personal mode answers only to its own host names (stops DNS rebinding)."""
    allowed = {"localhost", "127.0.0.1", "::1", "testserver", *server.allowed_hosts}
    if server.host not in ("0.0.0.0", "::"):
        allowed.add(server.host)
    if "*" in allowed:
        return

    from .remote import on_remote_port
    settings = app.state.services.settings
    tailnet = settings.remote.tailnet_host.strip().lower().rstrip(".")

    @app.middleware("http")
    async def host_check(request: Request, call_next):
        host = (request.headers.get("host") or "").rsplit(":", 1)[0].strip("[]").lower()
        if tailnet and host == tailnet and on_remote_port(request, settings):   # your ts.net name, on the tailnet door only
            return await call_next(request)
        if host and host not in allowed and not request.url.path.startswith(HOST_EXEMPT):
            return JSONResponse({"error": f"host {host!r} not allowed; add it to [server] allowed_hosts"}, status_code=400)
        return await call_next(request)


MAX_BODY = 8 * 1024 * 1024   # JSON bodies (chat, notes, MCP calls); file uploads are multipart and capped per route (50 MB)


def _body_limit(app: FastAPI) -> None:
    """Refuse an oversized request before anything reads it: one huge body can't tie up memory or a worker."""

    @app.middleware("http")
    async def body_limit(request: Request, call_next):
        size = request.headers.get("content-length", "")
        multipart = request.headers.get("content-type", "").startswith("multipart/form-data")
        if size.isdigit() and int(size) > MAX_BODY and not multipart:
            return JSONResponse({"error": f"request body larger than {MAX_BODY // (1024 * 1024)} MB"}, status_code=413)
        return await call_next(request)


def _rate_limits(app: FastAPI, settings) -> None:
    """Token bucket per caller (api/ratelimit.py). Over the limit = 429 + Retry-After."""
    from .ratelimit import Limiter, caller_key
    div = 2 if settings.public else 1
    limiter = Limiter(settings.server.rate_per_min // div, settings.server.heavy_per_min // div)
    app.state.limiter = limiter

    @app.middleware("http")
    async def rate_limit(request: Request, call_next):
        wait = limiter.check(caller_key(request), request.url.path, request.method)
        if wait:
            from ..observability import REQUESTS
            REQUESTS.add(429, 0.0)
            return JSONResponse({"error": "too many requests: slow down and retry"}, status_code=429,
                                headers={"Retry-After": str(max(1, int(wait + 0.999)))})
        return await call_next(request)


_TOKEN_IN_PATH = re.compile(r"^(/api/capsules/shared/)[^/]+")


def log_path(path: str) -> str:
    """The path as the access log writes it. A share link's token is the key to that capsule (only its hash is
    stored), so it never goes into the log file in the clear."""
    return _TOKEN_IN_PATH.sub(r"\1[token]", path)


def _request_ids(app: FastAPI) -> None:
    """One id per request (incoming X-Request-ID or new), on the response, in log lines and in usage events: a trace.
    Added last, so it runs first and also times rate-limited and host-refused requests."""
    import time
    import uuid
    from ..observability import REQUESTS, request_id
    access = logging.getLogger("kbos.access")

    @app.middleware("http")
    async def with_request_id(request: Request, call_next):
        rid = (request.headers.get("x-request-id") or "")[:64] or uuid.uuid4().hex[:16]
        token = request_id.set(rid)
        start = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers["X-Request-ID"] = rid
            # guard rails `kbos secure probe` checks for (M43). setdefault: a route with its own stricter CSP keeps it
            response.headers.setdefault("X-Content-Type-Options", "nosniff")
            response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
            response.headers.setdefault("Referrer-Policy", "no-referrer")
            response.headers.setdefault("Content-Security-Policy", CSP)
            return response
        finally:
            ms = (time.perf_counter() - start) * 1000
            if status != 429:                              # the limiter already counted it
                REQUESTS.add(status, ms)
            if request.url.path.startswith(("/api/", "/v1/", "/mcp", "/metrics")):
                access.info("%s %s %s %.0f ms", request.method, log_path(request.url.path), status, ms)
            request_id.reset(token)


def _quietly(fn, *args) -> None:
    try:
        fn(*args)
    except Exception:  # noqa: BLE001 - a warm-up must never stop the server
        log.warning("search warm-up failed", exc_info=True)


def create_app(services: Services | None = None, embed_worker: bool | None = None) -> FastAPI:
    """embed_worker=True (or env KBOS_EMBED_WORKER=1, set by `kbos up`) runs the research worker inside this process,
    so one command starts everything. Durability is unchanged: tasks still live in SQLite with leases."""
    import os
    from contextlib import asynccontextmanager

    setup_logging()
    services = services or Services()
    if services.settings.observability.log_file and not services.settings.public:
        from ..logging_setup import add_log_file
        add_log_file(services.settings.data_dir / "logs" / "kbos.log")
    startup_check(services.settings)
    embed = (os.environ.get("KBOS_EMBED_WORKER") == "1") if embed_worker is None else embed_worker

    mcp_server = None  # Claude bridge at /mcp (personal mode only), set below

    @asynccontextmanager
    async def lifespan(_app):
        import asyncio
        import threading
        from contextlib import AsyncExitStack
        if not services.settings.public:              # big libraries: build the search map now, not on the first question
            from ..knowledge.search import warm
            threading.Thread(target=lambda: _quietly(warm, services.settings.db_path, services.settings.cache.preload_fts),
                             daemon=True).start()
        if embed and not services.settings.public:     # big library on a slow disk: count while nobody waits
            from .routes_brain import brain_stats
            from .routes_knowledge import overview_snapshot
            from .snapshot import snapshot
            snapshot(_app, "brain", brain_stats).warm(services)
            overview_snapshot(_app).warm(services)
        task = None
        if embed and not services.settings.public:
            from ..runtime.worker import worker_main
            task = asyncio.create_task(worker_main(services))
            log.info("embedded worker started")
        storage = None
        if embed and not services.settings.public:
            from ..storage_remote.scheduler import storage_loop      # M15: idle unless Telegram storage is configured
            storage = asyncio.create_task(storage_loop(services))
        sleeper = None
        if embed and not services.settings.public:
            from ..memory.loop.consolidate import sleep_loop                     # M10: consolidates memories when idle
            sleeper = asyncio.create_task(sleep_loop(services))
        team_clock = None
        if embed and not services.settings.public:
            from ..runtime.teams import team_loop                    # M26: scheduled teams + the daily log clock
            team_clock = asyncio.create_task(team_loop(services))
        alerts = None
        if embed and not services.settings.public:
            from ..notify import notify_loop                         # M27: phone alerts; idle unless they're on
            alerts = asyncio.create_task(notify_loop(services))
        thinker = None
        if embed and not services.settings.public:
            from ..brains.reflect import reflect_loop                # M41: background thinking; idle unless [brains] reflect
            thinker = asyncio.create_task(reflect_loop(services))
        speaker = None
        if embed and not services.settings.public:
            from ..proactive import proactive_loop                   # M47: KBOS speaks up; idle unless [proactive] on
            speaker = asyncio.create_task(proactive_loop(services))
        watcher = None
        if embed and not services.settings.public:
            from ..observer.daemon import observer_loop             # M67: watches sessions; idle unless [observer] on
            watcher = asyncio.create_task(observer_loop(services))
        async with AsyncExitStack() as stack:
            if mcp_server is not None:
                await stack.enter_async_context(mcp_server.session_manager.run())
            yield
        for t in (task, storage, sleeper, team_clock, alerts, thinker, speaker, watcher):
            if t:
                t.cancel()

    app = FastAPI(title="KBOS", version=__version__, lifespan=lifespan)
    app.state.services = services

    origins = services.settings.server.cors_origins
    if services.settings.public and not origins:
        origins = ["*"]  # public BYOK demo: any site may call it; there is no stored data to protect
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    if not services.settings.public:
        _trusted_hosts(app, services.settings.server)
    _rate_limits(app, services.settings)
    _body_limit(app)
    _request_ids(app)

    @app.exception_handler(ProviderError)
    async def provider_error(_: Request, exc: ProviderError) -> JSONResponse:
        return JSONResponse({"error": str(exc), "provider": exc.provider}, status_code=exc.status if exc.status in (400, 401, 403, 404, 429) else 502)

    from . import routes_system
    app.include_router(routes_system.router)
    for mod in _feature_routers():
        app.include_router(mod.router)
    if not services.settings.public:
        mcp_server = _mount_mcp(app, services)

    _mount_web(app)
    log.info("KBOS %s started in %s mode (privacy=%s)", __version__, services.settings.server.mode, services.settings.privacy.level)
    return app


def _feature_routers() -> list:
    """Routers added milestone by milestone. Import lazily so a broken optional feature can't stop /healthz."""
    import importlib

    out = []
    for name in ("routes_chat", "routes_knowledge", "routes_memory", "routes_runs", "routes_research",
                 "routes_compare", "routes_tools", "routes_integrations", "routes_evals", "routes_brain", "routes_wiki", "routes_claims", "routes_files", "routes_openai",
                 "routes_board", "routes_connectors", "routes_council", "routes_teams", "routes_loops", "routes_feedback", "routes_vocab", "routes_pocket", "routes_contextlab", "routes_learning", "routes_gateway", "routes_nudges", "routes_voice", "routes_voice_live", "routes_proof", "routes_troubleshoot", "routes_phone", "routes_grants", "routes_privacy", "routes_standing", "routes_capsules"):
        try:
            out.append(importlib.import_module(f"kbos.api.{name}"))
        except ModuleNotFoundError as exc:
            if exc.name != f"kbos.api.{name}":
                raise
    return out


def _mount_mcp(app: FastAPI, services: Services):
    """Streamable-HTTP MCP at /mcp (token-checked in kbos.mcp.asgi_endpoint). Missing `mcp` package = no route."""
    try:
        from ..mcp import mount_http
    except ModuleNotFoundError as exc:
        log.warning("MCP bridge disabled: %s", exc)
        return None
    return mount_http(app, services)


def _mount_web(app: FastAPI) -> None:
    """Serve the built React dashboard (app/web/dist) at / with SPA fallback."""
    if not WEB_DIST.exists():
        return
    import mimetypes
    mimetypes.add_type("application/manifest+json", ".webmanifest")   # the phone app (M27) installs from this
    app.mount("/assets", StaticFiles(directory=WEB_DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        target = (WEB_DIST / path).resolve()
        if path and target.is_file() and WEB_DIST.resolve() in target.parents:
            return FileResponse(target)
        # never cache the page itself: after an update the browser must pick up the new (hashed) bundle names
        return FileResponse(WEB_DIST / "index.html", headers={"Cache-Control": "no-cache, must-revalidate"})
