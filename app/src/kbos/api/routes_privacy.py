"""What KBOS stores and where it goes, and erasing one person (M65). Only the owner: no MCP tool erases."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from .auth import Caller, caller, personal_only

router = APIRouter(prefix="/api", dependencies=[Depends(personal_only)])


class EraseIn(BaseModel):
    name: str = Field(min_length=3, max_length=200)
    token: str = Field(min_length=8, max_length=64)
    documents: list[str] | str = Field(default_factory=list)


@router.get("/privacy/statement", response_class=PlainTextResponse)
def statement(request: Request, _: Caller = Depends(caller)):
    from ..privacy import statement as make
    return make(request.app.state.services)


@router.get("/privacy/erase")
def preview(name: str, request: Request, _: Caller = Depends(caller)):
    from ..privacy_erase import find
    try:
        return find(request.app.state.services, name)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/privacy/erase")
def erase(body: EraseIn, request: Request, _: Caller = Depends(caller)):
    from ..privacy_erase import erase as do
    try:
        return do(request.app.state.services, body.name, body.token, body.documents)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.delete("/conversations/{conversation_id}")
def delete_conversation(conversation_id: str, request: Request, _: Caller = Depends(caller)):
    from ..privacy_erase import delete_conversation as drop
    conn = request.app.state.services.db.conn
    if not conn.execute("SELECT 1 FROM conversations WHERE id=?", (conversation_id,)).fetchone():
        raise HTTPException(404, "conversation not found")
    drop(conn, conversation_id)
    return {"ok": True}
