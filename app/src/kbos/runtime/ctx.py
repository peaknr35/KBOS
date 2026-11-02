"""TaskCtx: everything a role needs for one task, with two backings —
durable (worker: events/checkpoints/usage in SQLite) and ephemeral (stateless /api/research/stream: events to a queue)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Callable

from ..storage import new_id, now, tx
from .personas import Persona

STAGE_OF_ROLE = {"director": "planning", "researcher": "researching", "coder": "researching", "analyst": "researching",
                 "writer": "writing", "verifier": "verifying", "council": "council", "loop": "loop"}


class NeedsInput(Exception):
    """The model asked the user a question, or a tool needs approval. Task waits as awaiting_input."""

    def __init__(self, question: str, kind: str = "question"):
        super().__init__(question)
        self.question, self.kind = question, kind


@dataclass
class TaskCtx:
    svc: Any
    run: dict
    task: dict
    persona: Persona
    provider_name: str | None = None
    byok_key: str | None = None
    model: str = ""                                          # per-role model ([roles.<role>] / persona), "" = provider default
    ephemeral: bool = False
    checkpoint: dict | None = None
    on_event: Callable[[dict], None] | None = None          # ephemeral sink
    kept_artifacts: list[dict] = field(default_factory=list)
    tokens_used: int = 0
    pack_applied: bool = False                                # upstream material was handed over as a context pack (M67)

    @property
    def role(self) -> str:
        return self.task["role"]

    @property
    def stage(self) -> str:
        return STAGE_OF_ROLE.get(self.role, "planning")

    @property
    def input(self) -> dict:
        v = self.task.get("input") or {}
        return json.loads(v) if isinstance(v, str) else v

    # ---------- events ----------
    def emit(self, type: str, message: str = "", **data) -> None:
        ev = {"type": type, "message": message, "stage": self.stage, "role": self.role, "task_id": self.task.get("id"),
              "persona": self.persona.name, "data": data}
        if self.ephemeral:
            if self.on_event:
                self.on_event(ev)
            return
        self.svc.events.emit(self.run["id"], type, message, task_id=self.task.get("id"), stage=self.stage,
                             data={**data, "role": self.role, "persona": self.persona.name})

    # ---------- checkpoints ----------
    def save_checkpoint(self, state: dict) -> None:
        self.checkpoint = state
        if self.ephemeral:
            return
        self.svc.db.conn.execute(
            "INSERT INTO checkpoints VALUES (?,?,?,?) ON CONFLICT(task_id) DO UPDATE SET step=excluded.step, state=excluded.state, updated_at=excluded.updated_at",
            (self.task["id"], state.get("step", 0), json.dumps(state, default=str), now()))

    # ---------- budget / usage ----------
    def budget_left(self) -> int:
        if self.ephemeral:
            return self.run.get("budget_tokens", 60000) - self.tokens_used
        r = self.svc.db.conn.execute("SELECT budget_tokens - tokens_used FROM runs WHERE id=?", (self.run["id"],)).fetchone()
        return r[0] if r else 0

    def add_usage(self, completion, parts: dict | None = None) -> None:
        """Record one model call: tokens in (context) / out (generated), cost, and what the prompt was made of."""
        n = (completion.tokens_in or 0) + (completion.tokens_out or 0)
        self.tokens_used += n
        if not self.ephemeral:
            self.svc.db.conn.execute("UPDATE runs SET tokens_used=tokens_used+?, cost_usd=cost_usd+?, updated_at=? WHERE id=?",
                                     (n, completion.cost_usd or 0.0, now(), self.run["id"]))
        self.emit("usage", f"{completion.tokens_in} in / {completion.tokens_out} out", tokens=n, tokens_in=completion.tokens_in,
                  tokens_out=completion.tokens_out, cost_usd=completion.cost_usd, model=completion.model, provider=completion.provider,
                  latency_ms=completion.latency_ms, tokens_cached=getattr(completion, "tokens_cached", 0),
                  saved_usd=getattr(completion, "saved_usd", 0.0), context={"parts": parts or {}})

    # ---------- artifacts ----------
    def save_artifact(self, kind: str, title: str, content, mime: str | None = None, inputs: list[str] | None = None) -> dict:
        if self.ephemeral:
            return self.keep_artifact(kind, title, content if isinstance(content, str) else json.dumps(content))
        return self.svc.artifacts.save(self.run["id"], self.task.get("id"), kind, title, content, mime, inputs=inputs)

    def keep_artifact(self, kind: str, title: str, content: str) -> dict:
        art = {"id": new_id("art"), "kind": kind, "title": title, "content": content, "run_id": self.run.get("id")}
        self.kept_artifacts.append(art)
        return {k: v for k, v in art.items() if k != "content"}
