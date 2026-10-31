"""The business vocabulary (M31): terms per scope, the review queue of proposed terms, and a document's tags."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from .auth import Caller, caller, personal_only

router = APIRouter(prefix="/api/vocab", dependencies=[Depends(personal_only)])


class TermIn(BaseModel):
    pref_label: str = Field(min_length=2, max_length=120)
    type: str = "concept"
    scope: str = "global"
    alt_labels: list[str] = Field(default_factory=list, max_length=50)
    definition: str | None = Field(default=None, max_length=1000)


class TermEdit(BaseModel):
    status: str = Field(pattern="^(active|proposed|retired)$")
    type: str | None = None
    pref_label: str | None = Field(default=None, max_length=120)


def _svc(request: Request):
    return request.app.state.services


def _err(exc):
    raise HTTPException(400, str(exc))


@router.get("/terms")
def terms(request: Request, scope: str | None = None, status: str | None = None, _: Caller = Depends(caller)):
    from ..vocab import VocabError, store
    try:
        return store.listing(_svc(request).db.conn, scope, status)
    except VocabError as exc:
        _err(exc)


@router.get("/review")
def review(request: Request, _: Caller = Depends(caller)):
    from ..vocab import store
    try:
        return store.to_review(_svc(request).db.conn)
    except Exception:  # noqa: BLE001 - before migration 0020
        return []


@router.post("/terms")
def add_term(body: TermIn, request: Request, _: Caller = Depends(caller)):
    from ..vocab import VocabError, store, tagger
    svc = _svc(request)
    try:
        t = store.add(svc.db.conn, body.pref_label, body.type, body.scope, alt_labels=body.alt_labels, definition=body.definition)
    except VocabError as exc:
        _err(exc)
    return {**t, "tagged": tagger.retag_term(svc.db.conn, svc.settings, t["id"])}


@router.patch("/terms/{term_id}")
def edit_term(term_id: str, body: TermEdit, request: Request, _: Caller = Depends(caller)):
    """Approve (status active), retire, or fix a proposed term's type or name. Approving re-tags its documents."""
    from ..vocab import VocabError, store, tagger
    svc = _svc(request)
    try:
        t = store.set_status(svc.db.conn, term_id, body.status, type=body.type, pref_label=body.pref_label)
    except VocabError as exc:
        _err(exc)
    return {**t, "tagged": tagger.retag_term(svc.db.conn, svc.settings, term_id) if t["status"] == "active" else 0}


@router.get("/documents/{document_id}")
def document_tags(document_id: str, request: Request, _: Caller = Depends(caller)):
    from ..vocab import store
    return store.links_for(_svc(request).db.conn, document_id=document_id)


@router.get("/types")
def types(_: Caller = Depends(caller)):
    from ..vocab.validate import relations, types, version
    return {"version": version(), "types": types(), "relations": relations()}
