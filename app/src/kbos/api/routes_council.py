"""The council and the specialist catalog: convene, list, read a verdict, ask one seat; browse and curate specialists."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from ..runtime import council, specialists
from .auth import Caller, caller, personal_only

router = APIRouter(prefix="/api", dependencies=[Depends(personal_only)])


class CouncilIn(BaseModel):
    question: str = Field(min_length=10, max_length=5000)
    quick: bool = False
    seats: list[str] = Field(default_factory=list, max_length=council.MAX_SEATS)
    everyone: bool = False
    provider: str | None = Field(default=None, max_length=40)


class AskIn(BaseModel):
    seat: str = Field(min_length=2, max_length=60)
    question: str = Field(min_length=5, max_length=5000)


class RosterIn(BaseModel):
    board: str | None = None
    default: list[str] | None = None


class StarIn(BaseModel):
    starred: bool = True


def _svc(request: Request):
    return request.app.state.services


@router.get("/council/seats")
def seats(request: Request, _: Caller = Depends(caller)):
    s = _svc(request).settings
    return {"seats": list(council.load_seats(s).values()), "roster": council.roster(s)}


@router.put("/council/roster")
def set_roster(body: RosterIn, request: Request, _: Caller = Depends(caller)):
    try:
        return council.save_roster(_svc(request).settings, board=body.board, default=body.default)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.post("/council")
def convene(body: CouncilIn, request: Request, _: Caller = Depends(caller)):
    try:
        return council.create_council(_svc(request), body.question, quick=body.quick, seats=body.seats or None,
                                      everyone=body.everyone, provider=body.provider)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.get("/council")
def councils(request: Request, limit: int = 20, _: Caller = Depends(caller)):
    rows = _svc(request).db.conn.execute(
        "SELECT id, goal, status, stage, created_at, finished_at, tokens_used, cost_usd FROM runs WHERE kind='council' "
        "ORDER BY created_at DESC LIMIT ?", (max(1, min(limit, 100)),)).fetchall()
    return [dict(r) for r in rows]


@router.get("/council/{run_id}")
def council_detail(run_id: str, request: Request, _: Caller = Depends(caller)):
    from ..runtime import scheduler
    svc = _svc(request)
    run = scheduler.get_run(svc, run_id)
    if not run or run.get("kind") != "council":
        raise HTTPException(404, "council not found")
    art = svc.artifacts.latest(run_id, "council")
    body = svc.artifacts.read_json(art["id"]) if art else None
    report = svc.artifacts.latest(run_id, "report")
    question = next((e for e in reversed(svc.events.since(run_id)) if e["type"] == "question"), None)
    return {"run": run, "council": body, "markdown": svc.artifacts.read_json(report["id"]).get("markdown") if report else "",
            "events": svc.events.since(run_id)[-40:], "question": question["message"] if question and run["status"] == "awaiting_input" else ""}


@router.post("/council/ask")
async def ask(body: AskIn, request: Request, c: Caller = Depends(caller)):
    try:
        return await council.ask_seat(_svc(request), body.seat, body.question, provider=c.provider)
    except KeyError:
        raise HTTPException(404, f"no seat '{body.seat}'")


@router.get("/specialists")
def catalog(request: Request, q: str = "", _: Caller = Depends(caller)):
    items = specialists.catalog(_svc(request).settings)
    if q:
        items = [x for x in items if q.lower() in f"{x['name']} {x['description']} {x['division']}".lower()]
    return items


@router.put("/specialists/{slug}/star")
def star(slug: str, body: StarIn, request: Request, _: Caller = Depends(caller)):
    try:
        specialists.set_star(_svc(request).settings, slug, body.starred)
    except KeyError:
        raise HTTPException(404, "no such specialist")
    return {"ok": True}
