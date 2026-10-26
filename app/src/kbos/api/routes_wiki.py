"""The LLM Wiki: browse pages, see the link graph, compile sources into it, file answers, lint, read the log."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from .auth import Caller, caller, personal_only

router = APIRouter(prefix="/api/wiki", dependencies=[Depends(personal_only)])


class CompileIn(BaseModel):
    document_ids: list[str] = Field(min_length=1, max_length=10)
    force: bool = False
    provider: str | None = None


class AnswerIn(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    answer: str = Field(min_length=1, max_length=200_000)
    citations: list[dict] = Field(default_factory=list, max_length=50)


@router.get("")
def overview(request: Request, _: Caller = Depends(caller)):
    w = request.app.state.services.wiki
    pages = w.pages()
    by_type: dict[str, int] = {}
    for p in pages:
        by_type[p["type"]] = by_type.get(p["type"], 0) + 1
    return {"dir": str(w.root), "pages": pages, "by_type": by_type}


@router.get("/page")
def page(ref: str, request: Request, _: Caller = Depends(caller)):
    p = request.app.state.services.wiki.page(ref)
    if not p:
        raise HTTPException(404, "no such wiki page")
    conn = request.app.state.services.db.conn
    p["source_docs"] = [{"id": d, "title": r[0], "location": r[1], "collection": r[2]}
                        for d in p["sources"] if (r := conn.execute("SELECT title, location, collection FROM documents WHERE id=?", (d,)).fetchone())]
    return p


@router.get("/graph")
def graph(request: Request, _: Caller = Depends(caller)):
    """Pages + links. `edges_idx` uses the brain's Knowledge item order (wiki pages first) so links draw between neurons."""
    svc = request.app.state.services
    g = svc.wiki.graph()
    order = [r[0] for r in svc.db.conn.execute("SELECT source_id FROM documents WHERE source='wiki' ORDER BY ingested_at DESC, id")]
    pos = {slug: i for i, slug in enumerate(order)}
    g["edges_idx"] = [[pos[a], pos[b]] for a, b in g["edges"] if a in pos and b in pos]
    g["order"] = order          # slug at each Knowledge item index, so a page opened anywhere can light its neuron
    return g


@router.get("/candidates")
def candidates(request: Request, _: Caller = Depends(caller), limit: int = 5, collection: str = "main", under: str = ""):
    """The next sources not yet in the wiki (or changed since they were compiled), optionally only under a folder."""
    from ..wiki.compile import candidates as pick
    svc = request.app.state.services
    col = collection if collection in ("main", "reference") else "main"
    ids = pick(svc, col, limit=min(limit, 50), under=under.strip() or None)
    remaining = len(pick(svc, col, limit=100_000, under=under.strip() or None))
    titles = {r[0]: r[1] for r in svc.db.conn.execute(
        f"SELECT id, title FROM documents WHERE id IN ({','.join('?' * len(ids))})", ids)} if ids else {}
    return {"documents": [{"id": d, "title": titles.get(d, d)} for d in ids], "remaining": remaining}


@router.get("/log")
def log(request: Request, _: Caller = Depends(caller), n: int = 30):
    return request.app.state.services.wiki.log_entries(min(n, 200))


@router.get("/lint")
def lint(request: Request, _: Caller = Depends(caller)):
    svc = request.app.state.services
    issues = svc.wiki.lint()
    svc.wiki.log("lint", f"{issues['total']} issues", "\n".join(f"- {k}: {len(v)}" for k, v in issues.items() if k != "total" and v))
    return issues


@router.post("/compile")
async def compile_docs(body: CompileIn, request: Request, _: Caller = Depends(caller)):
    from ..wiki.compile import compile_document
    svc = request.app.state.services
    results = []
    for d in body.document_ids:
        try:
            results.append(await compile_document(svc, d, force=body.force, provider=body.provider))
        except KeyError:
            results.append({"status": "error", "document": d, "reason": "document not found"})
    return {"results": results}


@router.post("/answer")
def file_answer(body: AnswerIn, request: Request, _: Caller = Depends(caller)):
    return request.app.state.services.wiki.file_answer(body.question, body.answer, body.citations)


@router.delete("/page")
def delete(ref: str, request: Request, _: Caller = Depends(caller)):
    if not request.app.state.services.wiki.delete_page(ref):
        raise HTTPException(404, "no such wiki page")
    return {"ok": True}
