"""One spoken turn (M48): the words you said → one checked ledger operation → what KBOS says back.

Quick questions are answered now through the normal answer path (your notes when they matter, cited on screen).
Work becomes a board card in Next, so it is drafted and run by agents in the background; you can keep talking,
correct it ("only the mobile app"), ask how it's going, or cancel it. Speech is only the surface: the reply text,
sources and approvals stay on screen, and nothing here approves a paid or outside-world step.
"""

from __future__ import annotations

import asyncio
import re

from ..storage import now
from . import ledger as L


def speakable(text: str, limit: int = 700) -> str:
    """What to say out loud: no citation marks, links or markdown, cut at a sentence near `limit`."""
    t = re.sub(r"\[S\d+\]|\[\d+\]", "", text or "")
    t = re.sub(r"\]\([^)]*\)", "]", t)
    t = re.sub(r"[`*_#>|\[\]]", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) <= limit:
        return t
    cut = t[:limit]
    end = max(cut.rfind(". "), cut.rfind("? "), cut.rfind("! "))
    return (cut[:end + 1] if end > limit // 2 else cut.rstrip() + "…") + " The rest is on screen."


def _status(conn) -> str:
    tasks, done = L.live(conn), L.deliverable(conn)
    if not tasks and not done:
        return "Nothing is running right now."
    parts = []
    for t in tasks[:3]:
        r = conn.execute("SELECT status, stage FROM runs WHERE id=?", (t["run_id"],)).fetchone() if t["run_id"] else None
        state = f"{r[0]}" + (f", {r[1]}" if r and r[1] else "") if r else "starting"
        parts.append(f"{t['objective'].splitlines()[0][:80]}: {state}")
    parts += [f"Ready for you: {t['objective'].splitlines()[0][:80]}" for t in done[:2]]
    return ". ".join(parts) + "."


async def _answer(svc, text: str, channel: str) -> tuple[str, str | None]:
    from ..knowledge.answer import answer_stream
    reply, answer_id = "", None
    async for ev in answer_stream(svc, text, channel=f"voice-{channel}", use_web=True, notes="auto"):
        if ev["type"] == "done":
            reply, answer_id = ev.get("answer") or reply, ev.get("answer_id")
        elif ev["type"] == "delta":
            reply += ev.get("text", "")
        elif ev["type"] == "error":
            reply = reply or f"I couldn't answer that: {ev.get('message', '')[:200]}"
    return reply.strip(), answer_id


def _start(svc, objective: str, channel: str, task_id: str | None = None, version: int = 1) -> tuple[dict, str]:
    """Background work: a board card in Next, so it's drafted, gated and run like any card."""
    from ..board import AGENT_READY
    conn = svc.db.conn
    title = objective.splitlines()[0][:180]
    brief = "\n".join(objective.splitlines()[1:])
    card = svc.board.add(title, brief=brief, labels=[AGENT_READY], status="next", origin=f"voice:{task_id or 'new'}")
    task = L.open_task(conn, objective, "run", channel, task_id=task_id, version=version, run_id=card.get("run_id"), card_id=card["id"])
    if card.get("run_id"):
        return task, "On it. Keep talking if you want to change anything; I'll tell you when it's ready."
    why = (card.get("comments") or [{}])[-1].get("body", "it isn't ready to start")
    L.finish(conn, task["id"], task["version"], why, status="failed")
    return L.latest(conn, task["id"]), f"I couldn't start it: {why.splitlines()[0][:200]}"


def _refine(svc, op: L.Op, channel: str) -> tuple[dict, str]:
    from ..runtime import scheduler
    conn = svc.db.conn
    cur = L.latest(conn, op.task_id)
    objective = f"{cur['objective']}\nCorrection: {op.text}"
    conn.execute("UPDATE task_ledger SET status='replaced', updated_at=? WHERE id=? AND version=?", (now(), cur["id"], cur["version"]))
    run = conn.execute("SELECT status FROM runs WHERE id=?", (cur["run_id"],)).fetchone() if cur["run_id"] else None
    if run and run[0] in ("done", "failed"):                     # finished: revise it from the same evidence
        try:
            scheduler.revise_run(svc, cur["run_id"], op.text)
            task = L.open_task(conn, objective, "run", channel, task_id=cur["id"], version=cur["version"] + 1,
                               run_id=cur["run_id"], card_id=cur["card_id"])
            return task, "Got it. I'm revising it with that."
        except (LookupError, ValueError):
            pass
    if run and run[0] not in ("done", "failed", "canceled"):    # still running: stop that version, start the new one
        scheduler.cancel_run(svc, cur["run_id"])
    task, said = _start(svc, objective, channel, task_id=cur["id"], version=cur["version"] + 1)
    return task, ("Got it. I've changed the task to that." if task["status"] == "live" else said)


def _cancel(svc, op: L.Op) -> str:
    from ..runtime import scheduler
    conn = svc.db.conn
    cur = L.latest(conn, op.task_id)
    if cur["run_id"]:
        run = conn.execute("SELECT status FROM runs WHERE id=?", (cur["run_id"],)).fetchone()
        if run and run[0] not in ("done", "failed", "canceled"):
            scheduler.cancel_run(svc, cur["run_id"])
    conn.execute("UPDATE task_ledger SET status='cancelled', updated_at=? WHERE id=? AND version=?", (now(), cur["id"], cur["version"]))
    return f"Cancelled: {cur['objective'].splitlines()[0][:100]}."


def _feedback(svc, text: str) -> str:
    conn = svc.db.conn
    last = conn.execute("SELECT answer_id FROM task_ledger WHERE answer_id IS NOT NULL ORDER BY created_at DESC LIMIT 1").fetchone()
    if not last:
        return "There's no answer of mine to rate yet."
    from ..memory.episodic.feedback import FeedbackError, give
    good = bool(re.search(r"\b(right|correct|perfect|good)\b", text, re.I)) and not re.search(r"\b(not|wrong|incorrect|nope)\b", text, re.I)
    correction = None
    if not good:
        m = re.search(r"\b(it'?s|it is|should be|actually)\b\s*(.+)$", text, re.I)
        correction = m.group(2).strip() if m else None
    try:
        give(svc, last[0], "good" if good else "bad", correction)
    except FeedbackError as exc:
        return f"I couldn't record that: {exc}"
    return "Thanks, noted." if good else ("Thanks, I've noted the correction." if correction else "Thanks. Tell me what's right and I'll remember it.")


async def turn(svc, text: str, channel: str = "web") -> dict:
    """Returns {transcript, op, decided_by, reply, speak, task, live, ready}."""
    conn = svc.db.conn
    text = (text or "").strip()
    if not text:
        return {"transcript": "", "op": "none", "reply": "I didn't catch that.", "speak": "I didn't catch that.", "task": None,
                "live": L.live(conn), "ready": L.deliverable(conn)}
    L.sync(svc)
    op = L.check(conn, await asyncio.to_thread(L.decide, svc, text))
    task, reply = None, ""
    if op.op == "stop":
        reply = ""                                   # the client stops playback; no work is touched
    elif op.op == "status":
        reply = _status(conn)
    elif op.op == "new":
        task, reply = await asyncio.to_thread(_start, svc, text, channel)
    elif op.op == "refine":
        task, reply = await asyncio.to_thread(_refine, svc, op, channel)
    elif op.op == "cancel":
        reply = _cancel(svc, op)
    elif op.op == "feedback":
        reply = _feedback(svc, text)
    elif op.op == "talk":
        reply, answer_id = await _answer(svc, text, channel)
        task = L.open_task(conn, text, "answer", channel, answer_id=answer_id)
        L.finish(conn, task["id"], task["version"], reply)
        task = L.latest(conn, task["id"])
    else:
        reply = op.note or "I didn't do anything with that."
    L.log_turn(conn, op, reply, channel)
    return {"transcript": text, "op": op.op, "decided_by": op.decided_by, "reply": reply,
            "speak": speakable(reply, svc.settings.voice.speak_max_chars), "task": task, "live": L.live(conn), "ready": L.deliverable(conn)}
