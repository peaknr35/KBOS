"""Context Lab (M34): suites, a no-cost preview of the submitted inputs, runs in the background, results and exports."""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import PlainTextResponse, Response
from pydantic import BaseModel, Field

from .auth import Caller, caller, personal_only

router = APIRouter(prefix="/api/contextlab", dependencies=[Depends(personal_only)])
_running: set = set()                 # keep a reference so background labs aren't garbage-collected mid-run


class PreviewIn(BaseModel):
    suite: str = Field(min_length=1, max_length=200)
    task: str = Field(min_length=1, max_length=200)
    strategies: list[str] | None = Field(default=None, max_length=12)
    perturbation: str = "none"


class RunIn(BaseModel):
    suite: str = Field(min_length=1, max_length=200)
    strategies: list[str] | None = Field(default=None, max_length=12)
    perturbations: list[str] | None = Field(default=None, max_length=12)
    tasks: list[str] | None = Field(default=None, max_length=200)
    repeats: int = Field(default=1, ge=1, le=20)
    provider: str | None = None
    model: str | None = None
    budget: int = Field(default=24000, ge=500, le=400000)
    fresh_summary: bool = False


def _svc(request: Request):
    return request.app.state.services


def _exp(svc, suite: str):
    from ..contextlab import LabError, runner
    try:
        return runner.load_experiment(svc, suite=suite)
    except LabError as exc:
        raise HTTPException(400, str(exc)) from None


@router.get("/suites")
def suites(request: Request, _: Caller = Depends(caller)):
    from ..contextlab import corpus
    return corpus.list_suites(_svc(request).settings.paths.data_dir)


@router.get("/suites/{name}")
def suite(name: str, request: Request, _: Caller = Depends(caller)):
    exp = _exp(_svc(request), name)
    return {"name": exp["name"], "title": exp["title"], "description": exp["description"], "sha256": exp["sha256"],
            "documents": [d["id"] for d in exp["documents"]], "contracts": [c["id"] for c in exp["contracts"]],
            "distractors": [d["id"] for d in exp["distractors"]], "strategies": exp["strategies"],
            "perturbations": exp["perturbations"],
            "tasks": [{"id": t["id"], "question": t["question"], "selected": t.get("selected", []),
                       "answer_key": t.get("expected") or {}} for t in exp["tasks"]]}


@router.post("/preview")
def preview(body: PreviewIn, request: Request, _: Caller = Depends(caller)):
    from ..contextlab import LabError, runner
    svc = _svc(request)
    try:
        return runner.preview(svc, _exp(svc, body.suite), body.task, body.strategies, body.perturbation)
    except LabError as exc:
        raise HTTPException(400, str(exc)) from None


@router.post("/runs")
async def start(body: RunIn, request: Request, who: Caller = Depends(caller)):
    from ..contextlab import LabError, runner
    from ..storage.db import new_id
    svc = _svc(request)
    exp = _exp(svc, body.suite)
    try:
        p = runner.plan(exp, body.strategies, body.perturbations, body.repeats, body.tasks)
    except LabError as exc:
        raise HTTPException(400, str(exc)) from None
    lab_id = new_id("ctx")
    task = asyncio.create_task(runner.run(svc, exp, strategies_=body.strategies, perturbations=body.perturbations,
                                          repeats=body.repeats, provider=body.provider or who.provider, model=body.model,
                                          budget_tokens=body.budget, fresh_summary=body.fresh_summary,
                                          only_tasks=body.tasks, lab_id=lab_id))
    _running.add(task)
    task.add_done_callback(_running.discard)
    return {"id": lab_id, "trials": p["trials"]}


@router.get("/runs")
def runs(request: Request, _: Caller = Depends(caller)):
    from ..contextlab import runner
    return runner.list_labs(_svc(request).settings)


@router.get("/runs/{lab_id}")
def run_detail(lab_id: str, request: Request, _: Caller = Depends(caller)):
    from ..contextlab import runner
    d = runner.lab_detail(_svc(request).settings, lab_id)
    if not d:
        raise HTTPException(404, "no such lab")
    return d


@router.get("/runs/{lab_id}/trials/{n}")
def trial(lab_id: str, n: int, request: Request, _: Caller = Depends(caller)):
    from ..contextlab import runner
    t = runner.trial_detail(_svc(request).settings, lab_id, n)
    if not t:
        raise HTTPException(404, "no such trial (infeasible and failed trials keep only their summary)")
    return t


@router.get("/runs/{lab_id}/export")
def export(lab_id: str, request: Request, format: str = "csv", _: Caller = Depends(caller)):
    from ..contextlab import report, runner
    d = runner.lab_detail(_svc(request).settings, lab_id)
    if not d:
        raise HTTPException(404, "no such lab")
    if format in ("md", "markdown"):
        return PlainTextResponse(report.to_markdown(d), media_type="text/markdown; charset=utf-8")
    if format == "csv":
        return PlainTextResponse(report.to_csv(d["results"]), media_type="text/csv; charset=utf-8")
    raise HTTPException(400, "format is csv or md")
