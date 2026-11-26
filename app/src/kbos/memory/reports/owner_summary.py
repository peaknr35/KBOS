"""The owner summary, rewritten once a day (M73 part 5): current focus, open threads, what's owed soon, and what changed
this week, built in code from the last 7 days. No model call, so it never invents a line.

It replaces instead of adding: a line that no longer holds is retired, and a retired line goes to the day's log
(an `events` row the daily log shows), never just deleted. Before each rewrite the current file is copied to
`snapshots/`. If you edited the summary by hand since KBOS last wrote it, KBOS doesn't write over your edit: the new
version is held in `held/` and named in the result, for you to merge.

`fade_counters` is the decay for the helped / hurt counters that never fade (M72's finding). It isn't run on its own
yet: M72 says a weight changes only against a measured baseline, and there isn't one. Run it by hand
(`kbos summary fade`) once there is.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from ...storage import activity, rows

TITLE = "# Owner summary"
DAYS = 7


def _since(days: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")


def build(svc) -> str:
    """Today's summary, from what's in the database."""
    conn, since = svc.db.conn, _since(DAYS)
    decisions = rows(conn.execute("SELECT title FROM decisions WHERE created_at >= ? ORDER BY created_at DESC LIMIT 5",
                                  (since,)).fetchall())
    threads = rows(conn.execute("SELECT content FROM memories WHERE status='active' AND kind='thread' "
                                "ORDER BY updated_at DESC LIMIT 8").fetchall())
    soon = (date.today() + timedelta(days=14)).isoformat()
    try:
        owed = rows(conn.execute(
            "SELECT a.title, a.direction, a.due_on, p.name FROM world_actions a LEFT JOIN world_people p ON p.id=a.person_id "
            "WHERE a.status='open' AND a.due_on IS NOT NULL AND a.due_on <= ? ORDER BY a.due_on LIMIT 8", (soon,)).fetchall())
    except Exception:  # noqa: BLE001 - before migration 0044
        owed = []
    added = conn.execute("SELECT COUNT(*) FROM memories WHERE created_at >= ? AND status='active'", (since,)).fetchone()[0]
    replaced = conn.execute("SELECT COUNT(*) FROM memories WHERE status='superseded' AND updated_at >= ?", (since,)).fetchone()[0]
    finished = conn.execute("SELECT COUNT(*) FROM runs WHERE finished_at >= ?", (since,)).fetchone()[0]
    lines = [TITLE, "", f"Built by KBOS from the last {DAYS} days; nothing here is written by a model.", ""]
    lines += ["## Current focus"] + ([f"- decided: {d['title']}" for d in decisions] or ["- (no decisions this week)"]) + [""]
    lines += ["## Open threads"] + ([f"- {t['content']}" for t in threads] or ["- (none open)"]) + [""]
    lines += ["## Owed in the next two weeks"] + (
        [f"- {'you owe' if o['direction'] == 'me' else 'owed to you by'} {o['name'] or 'someone'}: {o['title']} "
         f"(due {o['due_on']})" for o in owed] or ["- (nothing due)"]) + [""]
    lines += ["## What changed this week",
              f"- {added} new memories, {replaced} replaced, {len(decisions)} decisions, {finished} runs finished", ""]
    return "\n".join(lines)


def _bullets(text: str) -> list[str]:
    return [ln for ln in text.splitlines() if ln.startswith("- ") and not ln.startswith("- (")]


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def rewrite(svc, folder: Path | None = None) -> dict:
    """Rewrite the summary. Returns {written | held, retired, snapshot}."""
    folder = folder or svc.settings.summary_dir
    folder.mkdir(parents=True, exist_ok=True)
    path, state_file = folder / "owner-summary.md", folder / "state.json"
    state = json.loads(state_file.read_text(encoding="utf-8")) if state_file.is_file() else {}
    new = build(svc)
    stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    old = path.read_text(encoding="utf-8") if path.is_file() else ""
    if old and state.get("sha") and _sha(old) != state["sha"]:        # you edited it: never write over that blind
        held = folder / "held" / f"{stamp}.md"
        held.parent.mkdir(exist_ok=True)
        held.write_text(new, encoding="utf-8")
        state["last"] = date.today().isoformat()                    # held once today; the next try is tomorrow
        state_file.write_text(json.dumps(state), encoding="utf-8")
        activity(svc.db.conn, "summary", "owner summary held: you edited it, so today's version waits in "
                                         f"{held.name}", {"held": str(held)})
        return {"held": str(held), "retired": [], "snapshot": None}
    snapshot = None
    if old:
        snapshot = folder / "snapshots" / f"{stamp}.md"
        snapshot.parent.mkdir(exist_ok=True)
        shutil.copy2(path, snapshot)
    retired = [ln for ln in _bullets(old) if ln not in _bullets(new)]
    path.write_text(new, encoding="utf-8")
    state_file.write_text(json.dumps({"sha": _sha(new), "last": date.today().isoformat()}), encoding="utf-8")
    for ln in retired:                                              # retired lines go to the day's log, never just gone
        activity(svc.db.conn, "summary", f"retired from your summary: {ln[2:]}"[:500], {"line": ln})
    return {"written": str(path), "retired": retired, "snapshot": str(snapshot) if snapshot else None}


def rewrite_if_due(svc) -> dict | None:
    """Once per local date (from the idle sleep loop)."""
    folder = svc.settings.summary_dir
    state_file = folder / "state.json"
    try:
        last = json.loads(state_file.read_text(encoding="utf-8")).get("last") if state_file.is_file() else None
    except ValueError:
        last = None
    return None if last == date.today().isoformat() else rewrite(svc, folder)


def fade_counters(conn, half_life_days: int = 30) -> int:
    """Halve helped / hurt on memories not recalled within `half_life_days`, so old feedback fades (M72's zero_grad).
    Run by hand only, until M72's baseline exists. Returns how many memories changed."""
    cut = _since(half_life_days)
    return conn.execute(
        "UPDATE memories SET helped=helped/2, hurt=hurt/2 WHERE (helped > 0 OR hurt > 0) "
        "AND (last_recalled_at IS NULL OR last_recalled_at < ?)", (cut,)).rowcount
