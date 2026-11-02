"""Teams (saved swarms) and versions: list and launch teams, schedule them; the installed version, What's new."""

from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from .. import __version__
from ..runtime import teams
from .auth import Caller, caller, personal_only

router = APIRouter(prefix="/api", dependencies=[Depends(personal_only)])
CHECK_EVERY_S = 86400


class TeamRunIn(BaseModel):
    vars: dict[str, str] = Field(default_factory=dict)
    provider: str | None = Field(default=None, max_length=40)
    budget_tokens: int | None = Field(default=None, ge=1000, le=2_000_000)


class ScheduleIn(BaseModel):
    when: str | None = Field(default=None, max_length=40)     # None = remove the schedule
    vars: dict[str, str] = Field(default_factory=dict)


def _svc(request: Request):
    return request.app.state.services


@router.get("/teams")
def list_teams(request: Request, _: Caller = Depends(caller)):
    s = _svc(request).settings
    return [teams.summary(s, t) for t in teams.load(s).values()]


@router.post("/teams/{key}/run")
def run_team(key: str, body: TeamRunIn, request: Request, _: Caller = Depends(caller)):
    try:
        return teams.launch(_svc(request), key, body.vars, provider=body.provider, budget=body.budget_tokens)
    except teams.TeamError as exc:
        raise HTTPException(400, str(exc))


@router.put("/teams/{key}/schedule")
def schedule_team(key: str, body: ScheduleIn, request: Request, _: Caller = Depends(caller)):
    try:
        return teams.set_schedule(_svc(request).settings, key, body.when, body.vars) or {"removed": True}
    except teams.TeamError as exc:
        raise HTTPException(400, str(exc))


class RoomIn(BaseModel):
    label: str = Field(max_length=60)
    after: list[str] = Field(default_factory=list, max_length=12)
    tools: list[str] = Field(default_factory=list, max_length=24)
    x: float | None = None
    y: float | None = None


class StationIn(BaseModel):
    rooms: list[RoomIn] = Field(max_length=16)


@router.get("/teams/{key}/station")
def get_station(key: str, request: Request, _: Caller = Depends(caller)):
    """The Station view (M28): rooms = seats, hallways = `after` handoffs, placed tools = the seat's grants."""
    try:
        return teams.station(_svc(request), key)
    except teams.TeamError as exc:
        raise HTTPException(404, str(exc))


@router.put("/teams/{key}/station")
def put_station(key: str, body: StationIn, request: Request, _: Caller = Depends(caller)):
    """Save hallways, grants and positions to YOUR copy of the team (data/teams/<key>.yaml)."""
    try:
        return teams.save_station(_svc(request), key, [r.model_dump() for r in body.rooms])
    except teams.TeamError as exc:
        raise HTTPException(400, str(exc))


# ---------------- version and What's new ----------------

def _updates_dir(svc) -> Path:
    d = Path(svc.settings.data_dir) / "updates"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _latest(svc) -> dict:
    """The newest version seen at the update source, checked at most once a day and only when [updates] check = true."""
    f = _updates_dir(svc) / "latest.json"
    try:
        cached = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
    except ValueError:
        cached = {}
    from ..privacy import outbound
    if not svc.settings.updates.check or outbound(svc.settings, "updates") \
            or time.time() - cached.get("checked", 0) < CHECK_EVERY_S:      # "local" asks nobody (M68)
        return cached
    from ..cli.update import UpdateError, check
    try:
        r = check(src=svc.settings.updates.source)
        cached = {"checked": time.time(), "latest": r["latest"], "update_available": r["update_available"]}
    except (UpdateError, OSError) as exc:
        cached = {"checked": time.time(), "error": str(exc)[:200]}
    f.write_text(json.dumps(cached), encoding="utf-8")
    return cached


@router.get("/version")
async def version(request: Request, _: Caller = Depends(caller)):
    svc = _svc(request)
    latest = await asyncio.to_thread(_latest, svc)
    return {"version": __version__, "check": svc.settings.updates.check, "latest": latest.get("latest", ""),
            "update_available": bool(latest.get("update_available")), "error": latest.get("error", "")}


@router.get("/changelog")
def whats_new(request: Request, _: Caller = Depends(caller), everything: bool = False):
    """CHANGELOG entries up to the installed version; `unseen` are the ones you haven't dismissed yet."""
    from ..cli.update import changelog, vkey
    svc = _svc(request)
    seen_f = _updates_dir(svc) / "seen.json"
    try:
        seen = json.loads(seen_f.read_text(encoding="utf-8")).get("version", "") if seen_f.exists() else ""
    except ValueError:
        seen = ""
    entries = changelog(upto=__version__)
    unseen = [e for e in entries if not seen or vkey(e["version"]) > vkey(seen)][:1 if not seen else None]
    return {"version": __version__, "seen": seen, "unseen": unseen, "entries": entries if everything else entries[:8]}


@router.post("/changelog/seen")
def mark_seen(request: Request, _: Caller = Depends(caller)):
    seen_f = _updates_dir(_svc(request)) / "seen.json"
    seen_f.write_text(json.dumps({"version": __version__}), encoding="utf-8")
    return {"seen": __version__}
