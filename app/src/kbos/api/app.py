"""FastAPI application factory. Run with `kbos serve` or `uvicorn --factory kbos.api.app:create_app`."""

from __future__ import annotations

import logging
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


HOST_EXEMPT = ("/api/integrations/whatsapp/webhook",)  # reached through a tunnel; Meta signs every call


def _trusted_hosts(app: FastAPI, server) -> None:
    """Second lock behind the API token: personal mode answers only to its own host names (stops DNS rebinding)."""
    allowed = {"localhost", "127.0.0.1", "::1", "testserver", *server.allowed_hosts}
    if server.host not in ("0.0.0.0", "::"):
        allowed.add(server.host)
    if "*" in allowed:
        return

    @app.middleware("http")
    async def host_check(request: Request, call_next):
        host = (request.headers.get("host") or "").rsplit(":", 1)[0].strip("[]").lower()
        if host and host not in allowed and not request.url.path.startswith(HOST_EXEMPT):
            return JSONResponse({"error": f"host {host!r} not allowed; add it to [server] allowed_hosts"}, status_code=400)
        return await call_next(request)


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
            threading.Thread(target=lambda: _quietly(warm, services.settings.db_path), daemon=True).start()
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
            from ..neuro.sleep import sleep_loop                     # M10: consolidates memories when idle
            sleeper = asyncio.create_task(sleep_loop(services))
        async with AsyncExitStack() as stack:
            if mcp_server is not None:
                await stack.enter_async_context(mcp_server.session_manager.run())
            yield
        for t in (task, storage, sleeper):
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
                 "routes_board", "routes_connectors"):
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
    app.mount("/assets", StaticFiles(directory=WEB_DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        target = (WEB_DIST / path).resolve()
        if path and target.is_file() and WEB_DIST.resolve() in target.parents:
            return FileResponse(target)
        # never cache the page itself: after an update the browser must pick up the new (hashed) bundle names
        return FileResponse(WEB_DIST / "index.html", headers={"Cache-Control": "no-cache, must-revalidate"})
