"""Grounded chat over SSE + conversation history."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from ..knowledge.answer import answer_stream
from ..storage import rows
from .auth import Caller, caller, personal_only
from .sse import sse, stream

router = APIRouter(prefix="/api")


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=20_000)
    conversation_id: str | None = Field(default=None, max_length=64)
    provider: str | None = Field(default=None, max_length=40)
    model: str | None = Field(default=None, max_length=120)
    use_web: bool = True
    notes: str = Field(default="auto", pattern="^(auto|always|never)$")   # auto: knowledge/intent.py decides


@router.post("/chat")
async def chat(body: ChatIn, request: Request, who: Caller = Depends(caller)):
    svc = request.app.state.services

    async def gen():
        try:
            async for ev in answer_stream(svc, body.message, conversation_id=body.conversation_id,
                                          provider=body.provider or who.provider, model=body.model,
                                          byok_key=who.byok_key, use_web=body.use_web, notes=body.notes):
                yield sse(ev["type"], ev)
        except Exception as exc:  # noqa: BLE001 - the last backstop (M68): the dashboard never waits on a dead stream
            yield sse("error", {"type": "error", "message": f"Couldn't answer: {type(exc).__name__} (run kbos doctor)"})
    return stream(gen())


@router.get("/conversations", dependencies=[Depends(personal_only)])
def conversations(request: Request, _: Caller = Depends(caller), limit: int = 50):
    db = request.app.state.services.db.conn
    return rows(db.execute("SELECT * FROM conversations ORDER BY updated_at DESC LIMIT ?", (min(limit, 200),)).fetchall())


@router.get("/conversations/{conv_id}", dependencies=[Depends(personal_only)])
def conversation(conv_id: str, request: Request, _: Caller = Depends(caller)):
    db = request.app.state.services.db.conn
    conv = db.execute("SELECT * FROM conversations WHERE id=?", (conv_id,)).fetchone()
    if not conv:
        raise HTTPException(404, "conversation not found")
    msgs = rows(db.execute("SELECT * FROM messages WHERE conversation_id=? ORDER BY created_at", (conv_id,)).fetchall(), ("citations",))
    return {**dict(conv), "messages": msgs}


@router.get("/messages/{message_id}", dependencies=[Depends(personal_only)])
def message(message_id: str, request: Request, _: Caller = Depends(caller)):
    """One message and the conversation it belongs to: where a memory's source links to (M60)."""
    db = request.app.state.services.db.conn
    m = db.execute("SELECT * FROM messages WHERE id=?", (message_id,)).fetchone()
    if not m:
        raise HTTPException(404, "message not found (it may have been deleted)")
    return rows([m], ("citations", "trace"))[0]


@router.get("/answers/{answer_id}/provenance", dependencies=[Depends(personal_only)])
def provenance(answer_id: str, request: Request, _: Caller = Depends(caller)):
    """How an answer was made (M60): the memories and documents it used, and what it left out and why."""
    from ..knowledge.provenance import simple
    db = request.app.state.services.db.conn
    m = db.execute("SELECT trace FROM messages WHERE id=? AND role='assistant'", (answer_id,)).fetchone()
    if not m:
        raise HTTPException(404, "answer not found")
    trace = rows([m], ("trace",))[0]["trace"] or {}
    if trace.get("provenance"):
        return trace["provenance"]
    if trace.get("approved_answer"):
        return simple(f"your approved answer {trace['approved_answer']}")
    if trace.get("cached"):
        return simple("the cache: the same question was answered before")
    return simple("no record (an answer from before M60, or general knowledge without your notes)")
