"""OpenAI-compatible endpoint: any OpenAI-style chat app can talk to your second brain.

Point the app at base URL `http://127.0.0.1:8787/v1` with API key = your `KBOS_API_TOKEN`.
Model `kbos` answers with your default provider; `kbos/<provider>` (e.g. `kbos/openai`) picks one.
Every answer is grounded the same way as the dashboard chat (memory recall + your notes, web fallback) and ends
with its `[S#]` sources. Read-only: nothing is archived and nothing is remembered from these calls.
Only the latest user message is the question; earlier turns aren't searched. Personal mode only.
"""

from __future__ import annotations

import json
import time
import uuid

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

from ..knowledge.answer import answer_stream
from .auth import Caller, caller, personal_only

router = APIRouter(prefix="/v1", dependencies=[Depends(personal_only)])


class Msg(BaseModel):
    role: str
    content: str | list | None = ""


class ChatCompletionIn(BaseModel):
    model: str = Field(default="kbos", max_length=160)
    messages: list[Msg] = Field(min_length=1)
    stream: bool = False
    # temperature, max_tokens, … are accepted and ignored (KBOS sets its own grounded prompt)


def _text(content) -> str:
    if isinstance(content, list):   # [{"type": "text", "text": "..."}] content parts
        return " ".join(p.get("text", "") for p in content if isinstance(p, dict))
    return content or ""


def _provider(model: str, settings) -> str | None:
    if model.startswith("kbos/"):
        name = model.split("/", 1)[1]
        return name if name in settings.providers else None
    return None


def _sources(citations: list[dict]) -> str:
    if not citations:
        return ""
    return "\n\nSources:\n" + "\n".join(f"[{c['id']}] {c['title']} — {c['location']}" for c in citations)


def _error(message: str, status: int = 502) -> JSONResponse:
    return JSONResponse({"error": {"message": message, "type": "kbos_error"}}, status_code=status)


@router.get("/models")
def models(request: Request, _: Caller = Depends(caller)) -> dict:
    s = request.app.state.services.settings
    names = ["kbos"] + [f"kbos/{n}" for n in s.providers]
    return {"object": "list", "data": [{"id": n, "object": "model", "created": 0, "owned_by": "kbos"} for n in names]}


@router.post("/chat/completions")
async def chat_completions(body: ChatCompletionIn, request: Request, who: Caller = Depends(caller)):
    svc = request.app.state.services
    question = next((_text(m.content) for m in reversed(body.messages) if m.role == "user"), "").strip()
    if not question:
        return _error("no user message to answer", 400)
    if body.model.startswith("kbos/") and _provider(body.model, svc.settings) is None:
        return _error(f"unknown model '{body.model}'; GET /v1/models lists them", 404)
    provider = _provider(body.model, svc.settings) or who.provider
    cid, created = f"chatcmpl-{uuid.uuid4().hex[:24]}", int(time.time())
    events = answer_stream(svc, question, provider=provider, byok_key=who.byok_key, channel="openai", persist=False)

    if not body.stream:
        done, err = None, None
        async for ev in events:
            if ev["type"] == "error":
                err = ev["message"]
            elif ev["type"] == "done":
                done = ev
        if done is None:
            return _error(err or "no answer")
        u = done["usage"]
        return {"id": cid, "object": "chat.completion", "created": created, "model": body.model,
                "choices": [{"index": 0, "finish_reason": "stop",
                             "message": {"role": "assistant", "content": done["answer"] + _sources(done["citations"])}}],
                "usage": {"prompt_tokens": u["tokens_in"], "completion_tokens": u["tokens_out"],
                          "total_tokens": u["tokens_in"] + u["tokens_out"]}}

    def chunk(delta: dict, finish: str | None = None) -> str:
        return "data: " + json.dumps({"id": cid, "object": "chat.completion.chunk", "created": created, "model": body.model,
                                      "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}) + "\n\n"

    async def gen():
        yield chunk({"role": "assistant"})
        async for ev in events:
            if ev["type"] == "delta":
                yield chunk({"content": ev["text"]})
            elif ev["type"] == "error":
                yield chunk({"content": f"\n\n[KBOS error: {ev['message']}]"})
            elif ev["type"] == "done" and ev["citations"]:
                yield chunk({"content": _sources(ev["citations"])})
        yield chunk({}, "stop")
        yield "data: [DONE]\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})
