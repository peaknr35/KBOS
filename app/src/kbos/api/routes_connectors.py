"""Connections: what KBOS is connected to (MCP connectors), importing Claude's, syncing, and this computer's profile
and access level. Owner only (a board token gets 401: these reach your whole second brain and your machine)."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from .. import connectors as C
from ..config import ConnectorCfg
from ..connectors.client import ConnectorError
from .auth import Caller, caller, personal_only

router = APIRouter(prefix="/api", dependencies=[Depends(personal_only)])


class ConnectorIn(BaseModel):
    name: str
    url: str = ""
    command: str = ""
    args: list[str] = []
    env_keys: list[str] = []
    headers: dict[str, str] = {}
    approval: str = "auto"
    desktop: bool = False
    local: bool | None = None
    sync_resources: list[str] = []
    description: str = ""


class ToggleIn(BaseModel):
    enabled: bool


class ImportIn(BaseModel):
    names: list[str] | None = None
    move_secrets: bool = False


class AccessIn(BaseModel):
    access: str


def _s(request: Request):
    return request.app.state.services


def _fail(exc: Exception):
    raise HTTPException(404 if isinstance(exc, KeyError) else 400, str(exc).strip("'\""))


@router.get("/connectors")
def list_connectors(request: Request, _: Caller = Depends(caller)):
    s = _s(request).settings
    return {"connectors": C.status(s), "computer_access": s.computer.access}


@router.post("/connectors")
async def add(body: ConnectorIn, request: Request, _: Caller = Depends(caller)):
    s = _s(request).settings
    cfg = ConnectorCfg(transport="http" if body.url else "stdio", **body.model_dump())
    try:
        C.add(s, cfg)
    except ValueError as exc:
        _fail(exc)
    try:
        await C.test(s, cfg.name)
    except ConnectorError as exc:
        return {"added": cfg.name, "error": str(exc)}
    return {"added": cfg.name}


@router.post("/connectors/notebooklm")
async def add_notebooklm(request: Request, _: Caller = Depends(caller)):
    """The NotebookLM preset (M28): needs notebooklm-mcp-cli installed and `nlm login` done by you."""
    from ..connectors import notebooklm
    try:
        return await notebooklm.connect(_s(request).settings)
    except ValueError as exc:               # not installed yet: the setup steps are the answer, not a failure
        return {"name": "notebooklm", "tools": 0, "missing": [], "warning": notebooklm.WARNING, "error": str(exc),
                "setup": True}


@router.post("/connectors/{name}/test")
async def test(name: str, request: Request, _: Caller = Depends(caller)):
    try:
        info = await C.test(_s(request).settings, name)
    except (KeyError, ConnectorError) as exc:
        _fail(exc)
    return {"tools": info["tools"], "resources": info["resources"]}


@router.get("/connectors/{name}/tools")
def tools(name: str, request: Request, _: Caller = Depends(caller)):
    s = _s(request).settings
    info = C.cached(s, name)
    if info is None:
        raise HTTPException(404, "not tested yet")
    try:
        info = {**info, "tools": C.offered(C.get(s, name), info)}
    except KeyError as exc:
        _fail(exc)
    return {**info, "names": {t["name"]: C.tool_name(name, t["name"]) for t in info["tools"]}}


@router.post("/connectors/{name}/enabled")
def toggle(name: str, body: ToggleIn, request: Request, _: Caller = Depends(caller)):
    try:
        C.update(_s(request).settings, name, enabled=body.enabled)
    except (KeyError, ValueError) as exc:
        _fail(exc)
    return {"name": name, "enabled": body.enabled}


@router.delete("/connectors/{name}")
def remove(name: str, request: Request, _: Caller = Depends(caller)):
    try:
        C.remove(_s(request).settings, name)
    except KeyError as exc:
        _fail(exc)
    return {"removed": name}


@router.post("/connectors/{name}/sync")
async def sync(name: str, request: Request, _: Caller = Depends(caller)):
    from ..connectors.sync import sync as run
    try:
        return await run(_s(request), name)
    except (KeyError, ConnectorError) as exc:
        _fail(exc)


@router.get("/connectors/import")
def import_preview(request: Request, _: Caller = Depends(caller)):
    from ..connectors.importer import preview
    return {"servers": preview(_s(request).settings)}


@router.post("/connectors/import")
def import_apply(body: ImportIn, request: Request, _: Caller = Depends(caller)):
    from ..connectors.importer import apply
    return {"added": apply(_s(request).settings, names=body.names, move_secrets=body.move_secrets)}


@router.get("/computer")
async def computer(request: Request, _: Caller = Depends(caller)):
    from ..computer import profile
    return await asyncio.to_thread(profile, _s(request))


@router.post("/computer/scan")
async def scan(request: Request, _: Caller = Depends(caller)):
    from ..computer import scan as run
    p = await asyncio.to_thread(run, _s(request))
    return {"document": p["document"], "apps": len(p["apps"]), "projects": len(p["projects"]), "git_repos": len(p["git_repos"])}


@router.get("/computer/suggest")
async def suggest(request: Request, _: Caller = Depends(caller)):
    from ..computer import suggest as run
    return {"folders": await asyncio.to_thread(run, _s(request))}


@router.post("/computer/access")
def access(body: AccessIn, request: Request, _: Caller = Depends(caller)):
    if body.access not in ("read", "commands", "full"):
        raise HTTPException(400, "access is read, commands or full")
    s = _s(request).settings
    saved = False
    if s._source is not None:          # only the instance that loaded your settings.toml writes it back (never a test/demo)
        from ..cli.main import _set_setting
        _set_setting("computer", "access", body.access, path=s._source)
        saved = True
    s.computer.access = body.access    # live: the tool registry reads it at call time
    return {"computer_access": body.access, "saved": saved}
