"""Tools exposed directly to the dashboard: calendar, code sandbox, Google Docs export, personas, Notion sync."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from ..runtime import personas
from ..tools.calendar import create_event, list_events
from ..tools.gdocs import export_report, markdown_to_html
from ..tools.sandbox import SandboxUnavailable, run_code
from .auth import Caller, caller, personal_only

router = APIRouter(prefix="/api")


class EventIn(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    start: str = Field(min_length=10, max_length=40)
    end: str | None = Field(default=None, max_length=40)
    location: str = Field(default="", max_length=300)
    notes: str = Field(default="", max_length=5000)


class CodeIn(BaseModel):
    code: str = Field(min_length=1, max_length=100_000)
    timeout: int = Field(default=10, ge=1, le=30)


class ExportIn(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    markdown: str = Field(min_length=1, max_length=2_000_000)


class PersonaIn(BaseModel):
    name: str = Field(min_length=2, max_length=60)
    role: str = Field(pattern=r"^(director|researcher|writer|verifier)$")
    description: str = Field(default="", max_length=300)
    provider: str = Field(default="default", max_length=40)
    model: str = Field(default="default", max_length=120)
    retrieval_profile: str = Field(default="answer", pattern=r"^(answer|act)$")
    allowed_tools: list[str] = Field(default_factory=list, max_length=12)
    max_steps: int = Field(default=6, ge=1, le=20)
    instructions: str = Field(default="", max_length=8000)


@router.get("/calendar", dependencies=[Depends(personal_only)])
async def calendar(request: Request, _: Caller = Depends(caller), date: str | None = None):
    return await list_events(request.app.state.services, date)


@router.post("/calendar", dependencies=[Depends(personal_only)])
async def calendar_create(body: EventIn, request: Request, _: Caller = Depends(caller)):
    return await create_event(request.app.state.services, body.title, body.start, body.end, body.location, body.notes)


@router.post("/sandbox/run", dependencies=[Depends(personal_only)])
async def sandbox_run(body: CodeIn, request: Request, _: Caller = Depends(caller)):
    try:
        return await run_code(request.app.state.services, body.code, body.timeout)
    except SandboxUnavailable as exc:
        raise HTTPException(503, str(exc))


@router.post("/export/gdocs")
async def export_gdocs(body: ExportIn, request: Request, _: Caller = Depends(caller)):
    """Google Doc URL when Google is connected; otherwise Docs-ready HTML (paste or File → Open in Docs)."""
    return await export_report(request.app.state.services, body.title, body.markdown)


@router.post("/export/html", response_class=HTMLResponse)
def export_html(body: ExportIn, _: Caller = Depends(caller)):
    return HTMLResponse(markdown_to_html(body.markdown, body.title),
                        headers={"Content-Disposition": f'attachment; filename="{body.title[:60]}.html"'})


@router.get("/personas")
def list_personas(_: Caller = Depends(caller)):
    return [p.to_dict() for p in personas.load_personas().values()]


@router.post("/personas", dependencies=[Depends(personal_only)])
def save_persona(body: PersonaIn, request: Request, _: Caller = Depends(caller)):
    known = set(request.app.state.services.tools.tools)
    unknown = [t for t in body.allowed_tools if t not in known]
    if unknown:
        raise HTTPException(400, f"unknown tools: {unknown}")
    try:
        return personas.save_persona(body.model_dump()).to_dict()
    except ValueError as exc:
        raise HTTPException(400, str(exc))


@router.delete("/personas/{name}", dependencies=[Depends(personal_only)])
def delete_persona(name: str, _: Caller = Depends(caller)):
    try:
        personas.delete_persona(name)
    except KeyError:
        raise HTTPException(404, "persona not found")
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    return {"ok": True}


@router.get("/judge")
def judge_status(request: Request, _: Caller = Depends(caller)):
    """The Jev judge subagent: is it on, why not, what it decides, and the thresholds it acts on."""
    from ..config import secret
    from ..judge import questions as Q
    svc = request.app.state.services
    j, s = svc.judge, svc.settings
    reason = ("public mode never uses the owner's keys" if s.public else "privacy level is 'local'" if s.privacy.level == "local"
              else "disabled in [judge]" if not s.judge.enabled else f"set {s.judge.api_key_env} in .env" if not secret(s.judge.api_key_env)
              else "")
    calls = 0 if s.public else svc.db.conn.execute(
        "SELECT COUNT(*) FROM events WHERE type='usage' AND json_extract(data,'$.role')='judge'").fetchone()[0]
    return {
        "available": j.available, "reason": reason, "model": s.judge.model, "calls": calls,
        "features": {f: getattr(s.judge, f) for f in ("memory_gate", "evidence_filter", "citation_check", "intent_routing")},
        "questions_file": "app/src/kbos/judge/questions.py",
        "thresholds": {"yes": Q.YES, "no": Q.NO, "remember": Q.MEMORY_REMEMBER, "review": Q.MEMORY_REVIEW,
                       "passage_relevance_min": Q.PASSAGE_RELEVANCE_MIN, "passage_evidence_min": Q.PASSAGE_EVIDENCE_MIN,
                       "passage_injection_max": Q.PASSAGE_INJECTION_MAX, "citation_unsupported": Q.CITATION_UNSUPPORTED,
                       "contradicts": Q.CONTRADICTS, "intent_min_confidence": Q.INTENT_MIN_CONFIDENCE},
    }


@router.get("/tools")
def list_tools(request: Request, _: Caller = Depends(caller)):
    reg = request.app.state.services.tools
    return [{"name": t.name, "description": t.description, "requires_approval": t.requires_approval, "network": t.network,
             "available": reg.usable(t)} for t in reg.tools.values()]


@router.get("/plugins", dependencies=[Depends(personal_only)])
def plugins(request: Request, _: Caller = Depends(caller)):
    """app/plugins/ folders: enabled or which .env keys are missing (never the key values), and their tools."""
    from ..tools.plugins import listing
    request.app.state.services.tools.refresh_plugins()
    return listing()


@router.get("/crew", dependencies=[Depends(personal_only)])
def crew(request: Request, _: Caller = Depends(caller)):
    """How runs are staffed: crew size, parallelism, executor and the model each role uses."""
    s = request.app.state.services.settings
    roles = {}
    for role in ("director", "researcher", "coder", "analyst", "writer", "verifier"):
        r, p = s.roles.get(role), personas.get_persona(None, role)
        roles[role] = {"provider": (r.provider if r and r.provider else "") or (p.provider if p.provider != "default" else "") or s.models.default,
                       "model": (r.model if r and r.model else "") or (p.model if p.model != "default" else "") or "provider default",
                       "tools": p.allowed_tools}
    return {"max_workers": s.runtime.max_workers, "max_parallel_tasks": s.runtime.max_parallel_tasks,
            "executor": s.runtime.executor, "roles": roles, "embedding": s.models.embedding or None}


@router.post("/integrations/notion/sync", dependencies=[Depends(personal_only)])
async def notion_sync(request: Request, _: Caller = Depends(caller)):
    from ..integrations.notion import ingest_notion
    try:
        return await ingest_notion(request.app.state.services)
    except RuntimeError as exc:
        raise HTTPException(400, str(exc))
