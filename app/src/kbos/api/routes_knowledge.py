"""Knowledge base: upload files, add notes, list/search/delete documents."""

from __future__ import annotations

import re
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field

from .auth import Caller, caller, personal_only
from .snapshot import snapshot

router = APIRouter(prefix="/api/knowledge", dependencies=[Depends(personal_only)])
MAX_UPLOAD = 50 * 1024 * 1024


class NoteIn(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    text: str = Field(min_length=1, max_length=2_000_000)
    source: str = Field(default="note", pattern=r"^(note|obsidian|markdown|whatsapp)$")
    source_id: str | None = Field(default=None, max_length=500)


class PathIn(BaseModel):
    path: str = Field(min_length=1, max_length=1000)
    collection: str | None = Field(default=None, pattern=r"^(main|reference)$")


@router.get("")
def overview(request: Request, _: Caller = Depends(caller)):
    return _overview(request).get(request.app.state.services)


def _overview(request: Request):
    return overview_snapshot(request.app)


def overview_snapshot(app):
    """The stats count every document and passage: served via snapshot once that gets slow (api/snapshot.py)."""
    return snapshot(app, "knowledge", lambda svc: {"stats": svc.knowledge.stats(), "documents": svc.knowledge.documents()})


@router.get("/projects")
def projects(request: Request, _: Caller = Depends(caller), limit: int = 100):
    """Your projects (project folder labels), most recently changed first."""
    return request.app.state.services.knowledge.projects(min(limit, 500))


@router.get("/search")
def search(q: str, request: Request, _: Caller = Depends(caller), limit: int = 8):
    hits = request.app.state.services.knowledge.search(q, limit=min(limit, 50))
    return [h.__dict__ for h in hits]


@router.post("/notes")
def add_note(body: NoteIn, request: Request, _: Caller = Depends(caller)):
    _overview(request).invalidate()
    return request.app.state.services.knowledge.ingest_text(body.title, body.text, source=body.source, source_id=body.source_id)


@router.post("/upload")
async def upload(request: Request, files: list[UploadFile] = File(...), _: Caller = Depends(caller)):
    svc = request.app.state.services
    _overview(request).invalidate()
    dest = svc.settings.data_dir / "sources"
    dest.mkdir(parents=True, exist_ok=True)
    results = []
    for f in files:
        name = re.sub(r"[^\w.\- ]", "_", Path(f.filename or "upload").name)
        if Path(name).suffix.lower() not in {".md", ".markdown", ".txt", ".pdf"}:
            raise HTTPException(400, f"{name}: only .md, .txt, .pdf are supported")
        data = await f.read()
        if len(data) > MAX_UPLOAD:
            raise HTTPException(413, f"{name}: larger than 50 MB")
        path = _free_path(dest / name, data)
        name = path.name
        path.write_bytes(data)
        results.append({"file": name, **svc.knowledge.ingest_file(path, source="pdf" if name.lower().endswith(".pdf") else "markdown")})
    return results


def _free_path(path: Path, data: bytes) -> Path:
    """Same name, same bytes → reuse it. Same name, different bytes → report-2.pdf, report-3.pdf … (never overwrite)."""
    n = 1
    candidate = path
    while candidate.exists() and candidate.read_bytes() != data:
        n += 1
        candidate = path.with_name(f"{path.stem}-{n}{path.suffix}")
    return candidate


@router.post("/ingest-path")
def ingest_path(body: PathIn, request: Request, _: Caller = Depends(caller)):
    """Index a folder already on the server (e.g. a mounted Obsidian vault)."""
    _overview(request).invalidate()
    try:
        return request.app.state.services.knowledge.ingest_path(body.path, collection=body.collection)
    except FileNotFoundError:
        raise HTTPException(404, "path not found on the server")


@router.delete("/documents/{doc_id}")
def delete(doc_id: str, request: Request, _: Caller = Depends(caller)):
    request.app.state.services.knowledge.delete_document(doc_id)
    _overview(request).invalidate()
    return {"ok": True}
