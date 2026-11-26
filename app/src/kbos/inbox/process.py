"""Process saved sessions (M73 part 4): each inbox file becomes memory proposals and a line in the day's log.

Claiming is atomic: a run renames `<name>.json` to `<name>.claimed` before reading it, and a rename either happens
once or fails, so two runs (sleep and `kbos inbox process` at once) never process one file twice. A claim older than
an hour (a run that crashed) goes back to the queue. Done files move to `done/` with a receipt next to them, written
by code from what happened, never by a model.

The messages are the owner's words read back later, and may hold pasted text, so they go in with source `session`
(medium trust): new things are proposals for `kbos memory review`, and instructions planted in pasted text are refused.
"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

from ..storage import activity

STALE_CLAIM_S = 3600
SOURCE = "session"


def _release_stale(folder: Path) -> int:
    n = 0
    for f in folder.glob("*.claimed"):
        if time.time() - f.stat().st_mtime > STALE_CLAIM_S:
            try:
                os.replace(f, f.with_suffix(".json"))
                n += 1
            except OSError:
                pass
    return n


def claim(path: Path) -> Path | None:
    """Take one file for this run, or None if another run already has it."""
    target = path.with_suffix(".claimed")
    try:
        os.rename(path, target)             # atomic on one volume: exactly one run wins
    except OSError:
        return None
    os.utime(target)
    return target


def receipt(name: str, body: dict, decisions: list) -> dict:
    """What happened to one saved session, counted by code."""
    by: dict[str, int] = {}
    for d in decisions:
        by[d.action] = by.get(d.action, 0) + 1
    return {"file": name, "session_id": body.get("session_id", ""), "saved_at": body.get("saved_at", ""),
            "processed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "messages": len(body.get("messages") or []), "outcomes": by,
            "proposals": [d.memory_id for d in decisions if d.action == "propose" and d.memory_id]}


def process(svc, folder: Path | None = None, limit: int = 50) -> list[dict]:
    """Process up to `limit` waiting files. Returns one receipt per file processed by this run."""
    folder = folder or svc.settings.inbox_sessions_dir
    if not folder.is_dir():
        return []
    _release_stale(folder)
    done_dir = folder / "done"
    out = []
    for path in sorted(folder.glob("*.json"))[:limit]:
        claimed = claim(path)
        if not claimed:
            continue
        try:
            body = json.loads(claimed.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            body = {"messages": []}
        decisions = []
        for text in body.get("messages") or []:
            decisions += svc.memory.observe(str(text), source=(SOURCE, f"session:{body.get('session_id', '')}"))
        r = receipt(path.name, body, decisions)
        done_dir.mkdir(parents=True, exist_ok=True)
        os.replace(claimed, done_dir / path.name)
        (done_dir / (path.stem + ".receipt.json")).write_text(json.dumps(r, indent=2), encoding="utf-8")
        activity(svc.db.conn, "inbox", f"saved session {r['session_id'][:8]}: {r['messages']} message(s), "
                                       f"{len(r['proposals'])} proposal(s)", r)
        out.append(r)
    return out


def render(r: dict) -> str:
    outcomes = ", ".join(f"{k} {v}" for k, v in sorted(r["outcomes"].items())) or "nothing worth keeping"
    return f"{r['file']}: {r['messages']} message(s) from session {r['session_id'][:8]} → {outcomes}"


def waiting(folder: Path) -> int:
    return len(list(folder.glob("*.json"))) if folder.is_dir() else 0
