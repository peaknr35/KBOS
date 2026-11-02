"""Access that ends (M65): grants for one written job. Only the owner (the dashboard, the CLI) creates one."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from .auth import Caller, caller, personal_only

router = APIRouter(prefix="/api/grants", dependencies=[Depends(personal_only)])


class GrantIn(BaseModel):
    scope: str = Field(pattern=r"^(computer|connector:[\w.\-]{1,60})$")
    level: str = "commands"
    job: str = Field(min_length=5, max_length=500)
    minutes: int = Field(default=60, ge=1, le=10080)
    run_id: str | None = Field(default=None, max_length=64)


def _conn(request: Request):
    return request.app.state.services.db.conn


@router.get("")
def listing(request: Request, _: Caller = Depends(caller), all: bool = False):
    from ..runtime.grants import effective, listing as ls
    s = request.app.state.services.settings
    return {"grants": ls(_conn(request), include_ended=all), "standing": s.computer.access,
            "in_force": effective(_conn(request), s)}


@router.post("")
def create(body: GrantIn, request: Request, _: Caller = Depends(caller)):
    from ..runtime.grants import GrantError, grant
    try:
        return grant(_conn(request), body.scope, body.level, body.job, body.minutes, body.run_id)
    except GrantError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/{grant_id}/end")
def end(grant_id: str, request: Request, _: Caller = Depends(caller)):
    from ..runtime.grants import end as stop
    if not stop(_conn(request), grant_id):
        raise HTTPException(404, "no open grant with that id")
    return {"ok": True}
