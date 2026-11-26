"""The Agent Daily Log (M27): one note per day in the vault's daily/ folder, built in code from what happened — no model
call, so it costs nothing and never invents anything.

What finished (runs, teams, loops, councils: goal, result, cost), what files were delivered, what's waiting on you,
failures and provider fallbacks, lessons used / learned / proposed, decisions made or due, your objectives, and the
day's spend. Written at [daily_log] at (from the `kbos up` clock, once per date) or on demand: `kbos log today`.
Re-running a day rewrites that day's note.
"""

from __future__ import annotations

import json
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

from ...storage import rows


def _bounds(day: date) -> tuple[str, str]:
    """The local day as UTC ISO bounds (created_at is stored in UTC)."""
    start = datetime.combine(day, time.min).astimezone().astimezone(timezone.utc)
    end = start + timedelta(days=1)
    return start.isoformat(timespec="seconds"), end.isoformat(timespec="seconds")


def _files(svc, run_id: str) -> int:
    d = Path(svc.settings.data_dir) / "runs" / run_id / "files"
    return sum(1 for f in d.rglob("*") if f.is_file() and f.name != "work.sqlite") if d.is_dir() else 0


def _result(svc, run: dict) -> str:
    """One phrase for how a run ended: a loop's score, a council's verdict, a team's files, or its status."""
    report = svc.artifacts.latest(run["id"], "report")
    data = svc.artifacts.read_json(report["id"]) if report else {}
    if run["kind"] == "loop" and data.get("loop"):
        lp = data["loop"]
        return f"{lp['score']}/100 ({' → '.join(map(str, lp['scores']))}){' passed' if lp['passed'] else ''}"
    if run["kind"] == "council":
        art = svc.artifacts.latest(run["id"], "council")
        v = svc.artifacts.read_json(art["id"]).get("verdict", {}) if art else {}
        return f"{v.get('label', run['status'])} {v.get('score', '')}".strip()
    return run["status"]


def build(svc, day: date | None = None) -> tuple[str, str, dict]:
    """(title, markdown, counts) for one local day."""
    from ...budget import spent
    from ...runtime.scheduler import inbox
    from ...runtime.teams import team_of
    from ..procedural import lessons
    day = day or datetime.now().date()
    lo, hi = _bounds(day)
    conn = svc.db.conn
    finished = rows(conn.execute(
        "SELECT * FROM runs WHERE finished_at >= ? AND finished_at < ? ORDER BY finished_at", (lo, hi)).fetchall())
    started_open = rows(conn.execute(
        "SELECT * FROM runs WHERE created_at >= ? AND created_at < ? AND finished_at IS NULL ORDER BY created_at",
        (lo, hi)).fetchall())
    failures = rows(conn.execute(
        "SELECT run_id, message FROM events WHERE created_at >= ? AND created_at < ? AND type='error' "
        "AND run_id != '_system' ORDER BY id DESC LIMIT 12", (lo, hi)).fetchall())
    fallbacks = rows(conn.execute(
        "SELECT message FROM events WHERE created_at >= ? AND created_at < ? AND (message LIKE '%moving to%' "
        "OR message LIKE 'Fallback:%') ORDER BY id DESC LIMIT 6", (lo, hi)).fetchall())
    usage = [json.loads(d or "{}") for (d,) in conn.execute(
        "SELECT data FROM events WHERE type='usage' AND created_at >= ? AND created_at < ?", (lo, hi))]
    cost = round(sum(u.get("cost_usd") or 0 for u in usage), 4)
    tokens = sum((u.get("tokens_in") or 0) + (u.get("tokens_out") or 0) for u in usage)
    try:
        used = rows(conn.execute("SELECT * FROM lessons WHERE kind='lesson' AND last_used >= ? AND last_used < ?",
                                 (lo, hi)).fetchall())
        new = rows(conn.execute("SELECT * FROM lessons WHERE created_at >= ? AND created_at < ?", (lo, hi)).fetchall())
        goals = lessons.objectives(conn)
    except Exception:  # noqa: BLE001 - before migration 0018
        used, new, goals = [], [], []
    decided = rows(conn.execute("SELECT id, title, decided_by, status FROM decisions WHERE created_at >= ? AND created_at < ?",
                                (lo, hi)).fetchall())
    due = rows(conn.execute("SELECT id, title, review_on FROM decisions WHERE review_on IS NOT NULL AND review_on <= ? "
                            "AND status != 'reviewed' ORDER BY review_on LIMIT 8", (day.isoformat(),)).fetchall())
    waiting = inbox(svc)

    lines = [f"What KBOS and its agents did on {day:%A %d %B %Y}. Built from the activity log; nothing here is "
             f"written by a model.", ""]
    lines += ["## Finished"] + ([
        f"- **{r['kind']}** {(('team ' + team_of(r) + ': ') if team_of(r) else '')}{r['goal'].splitlines()[0][:110]} "
        f"— {_result(svc, r)}, ${r['cost_usd'] or 0:.2f}"
        + (f", {n} file(s)" if (n := _files(svc, r['id'])) else "") + f" (`{r['id']}`)" for r in finished]
        or ["- Nothing finished."]) + [""]
    if started_open:
        lines += ["## Started, still going"] + [f"- {r['kind']}: {r['goal'].splitlines()[0][:110]} — {r['status']} "
                                                f"(`{r['id']}`)" for r in started_open] + [""]
    lines += ["## Waiting on you"] + ([f"- {w['kind'].replace('_', ' ')}: {w['title'][:110]}" for w in waiting[:12]]
                                      or ["- Nothing."]) + [""]
    if failures or fallbacks:
        lines += ["## Problems"] + [f"- {f['message'][:160]} (`{f['run_id']}`)" for f in failures] + \
                 [f"- fallback: {f['message'][:160]}" for f in fallbacks] + [""]
    try:                                                    # M29: how the day's attempts turned out, and where they went wrong
        from ..episodic.episodes import stats as ep_stats
        es = ep_stats(svc.db.conn, days=1)
        if es["by_outcome"]:
            lines += ["## How it went"]
            lines += ["- " + " · ".join(f"{k} {v}" for k, v in sorted(es["by_outcome"].items()))]
            if es["by_attribution"]:
                lines += ["- where answers went wrong: " + " · ".join(f"{k.replace('_', ' ')} {v}"
                                                                   for k, v in sorted(es["by_attribution"].items()))]
            if es["edit_chars"]:
                lines += [f"- you corrected {es['edit_chars']} characters"]
            lines += [""]
    except Exception:  # noqa: BLE001 - before migration 0019
        pass
    if used or new:
        lines += ["## Lessons"]
        lines += [f"- used: {u['text'][:140]} ({u['scope']}, {u['uses']}× in all)" for u in used]
        lines += [f"- {'proposed for your review' if n_['status'] == 'proposed' else 'new'}: {n_['text'][:140]} "
                  f"({n_['scope']})" for n_ in new if n_["kind"] == "lesson"]
        lines += [""]
    if decided or due:
        lines += ["## Decisions"] + [f"- recorded: {d['title'][:120]} ({'draft from KBOS' if d['decided_by'] == 'kbos' else 'yours'})"
                                     for d in decided] + [f"- due for review: {d['title'][:120]} (since {d['review_on']})"
                                                          for d in due] + [""]
    saved = rows(conn.execute("SELECT message FROM events WHERE type='inbox' AND created_at >= ? AND created_at < ? "
                              "ORDER BY id", (lo, hi)).fetchall())
    retired = rows(conn.execute("SELECT message FROM events WHERE type='summary' AND created_at >= ? AND created_at < ? "
                                "ORDER BY id", (lo, hi)).fetchall())
    if retired:                                             # M73 part 5: what left your summary today, kept here
        lines += ["## Your summary"] + [f"- {r_['message']}" for r_ in retired] + [""]
    if saved:                                               # M73 part 4: sessions saved at their end, processed later
        lines += ["## Saved sessions"] + [f"- {s_['message']}" for s_ in saved] + [""]
    if goals:
        lines += ["## Your objectives"] + [f"- {g['text']}" for g in goals] + [""]
    lines += ["## Spend", f"- ${cost:.2f} and {tokens:,} tokens today"
              + (f" (last 24 h: ${spent(conn)['cost_usd']:.2f})" if day == datetime.now().date() else ""), ""]
    counts = {"finished": len(finished), "waiting": len(waiting), "problems": len(failures), "cost_usd": cost,
              "lessons_used": len(used), "decisions": len(decided)}
    return f"Daily log {day.isoformat()}", "\n".join(lines), counts


def write_daily_log(svc, day: str | date | None = None) -> dict:
    d = date.fromisoformat(day) if isinstance(day, str) and day else day if isinstance(day, date) else None
    title, body, counts = build(svc, d)
    page = svc.wiki.write_page(title, "daily", f"{counts['finished']} finished, {counts['waiting']} waiting, "
                               f"${counts['cost_usd']:.2f}", body, sources=["kbos:activity"])
    return {"title": title, "path": page.get("path", ""), **counts}


def latest(svc) -> dict | None:
    """The newest daily note (for Today's "Yesterday's log" and the phone)."""
    folder = Path(svc.settings.wiki_dir) / "daily"
    notes = sorted(folder.glob("*.md")) if folder.is_dir() else []
    if not notes:
        return None
    text = notes[-1].read_text(encoding="utf-8")
    body = text.split("---", 2)[-1].strip() if text.startswith("---") else text
    return {"name": notes[-1].stem, "markdown": body}


def _state_file(svc) -> Path:
    return Path(svc.settings.data_dir) / "daily-log.json"


def due(svc, at: datetime | None = None) -> str | None:
    """The date to write now, if [daily_log] at has passed today and today's isn't written yet (once per date)."""
    if not svc.settings.daily_log.enabled:
        return None
    at = at or datetime.now()
    try:
        h, m = (int(x) for x in svc.settings.daily_log.at.split(":", 1))
    except ValueError:
        return None
    if (at.hour, at.minute) < (h, m):
        return None
    f = _state_file(svc)
    try:
        last = json.loads(f.read_text(encoding="utf-8")).get("last", "") if f.exists() else ""
    except ValueError:
        last = ""
    return None if last == at.date().isoformat() else at.date().isoformat()


def tick(svc, at: datetime | None = None) -> dict | None:
    day = due(svc, at)
    if not day:
        return None
    f = _state_file(svc)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"last": day}), encoding="utf-8")      # first: never twice after a crash
    return write_daily_log(svc, day)
