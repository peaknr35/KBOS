"""Start-of-day briefing: recent memory, open threads, what's blocked, today's calendar, one suggested focus."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from ..storage import rows


def build_briefing(mem) -> dict:
    conn = mem.db.conn
    day_ago = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(timespec="seconds")
    threads = rows(conn.execute(
        "SELECT * FROM memories WHERE status='active' AND kind IN ('thread','commitment') ORDER BY pinned DESC, created_at ASC LIMIT 20").fetchall())
    conflicts = rows(conn.execute("SELECT * FROM memories WHERE status IN ('conflict','proposed') ORDER BY created_at DESC LIMIT 10").fetchall())
    questions = rows(conn.execute(
        """SELECT t.id AS task_id, t.run_id, t.role, t.question, r.goal FROM tasks t JOIN runs r ON r.id=t.run_id
           WHERE t.status='awaiting_input' ORDER BY t.updated_at""").fetchall())
    stuck = rows(conn.execute("SELECT id, goal, status, stage, error FROM runs WHERE status IN ('blocked','failed') ORDER BY updated_at DESC LIMIT 10").fetchall())
    running = rows(conn.execute("SELECT id, goal, status, stage FROM runs WHERE status IN ('queued','running') ORDER BY created_at").fetchall())
    finished = rows(conn.execute("SELECT id, goal, finished_at FROM runs WHERE status='done' AND finished_at >= ? ORDER BY finished_at DESC",
                                 (day_ago,)).fetchall())
    calendar = []
    try:
        from ..tools.calendar import events_for_day
        calendar = events_for_day(mem.db, mem.settings)
    except Exception:  # noqa: BLE001 - calendar is optional in the briefing
        pass

    three_days = (datetime.now(timezone.utc) - timedelta(days=3)).isoformat(timespec="seconds")
    handoff = conn.execute("SELECT content, created_at FROM memories WHERE kind='handoff' AND status='active' AND created_at >= ? "
                           "ORDER BY created_at DESC LIMIT 1", (three_days,)).fetchone()
    try:   # the brain's learned layer (M9/M10): new insights and claims that wait for you
        insights = rows(conn.execute("SELECT id, kind, title, body FROM insights WHERE status='new' ORDER BY id DESC LIMIT 5").fetchall())
        review = rows(conn.execute("SELECT id, statement, reason FROM claims WHERE status='needs_review' ORDER BY updated_at DESC LIMIT 5").fetchall())
    except Exception:  # noqa: BLE001 - database from before migration 0005
        insights, review = [], []
    try:   # decision records whose review date has come (memory/decisions.py)
        from .decisions import Decisions
        decisions_due = Decisions(mem).due()
    except Exception:  # noqa: BLE001 - database from before migration 0013
        decisions_due = []
    try:   # the shared board (board/): cards waiting on you, and cards agents finished since yesterday
        owner = (conn.execute("SELECT name FROM people WHERE role='owner' ORDER BY created_at LIMIT 1").fetchone() or ["you"])[0]
        board_waiting = rows(conn.execute("SELECT id, title FROM board_tasks WHERE status='waiting' AND labels LIKE ? ORDER BY updated_at",
                                          (f'%"waiting-on:{owner}"%',)).fetchall())
        board_done = conn.execute("SELECT COUNT(*) FROM board_tasks WHERE status='done' AND run_id IS NOT NULL AND done_at >= ?",
                                  (day_ago,)).fetchone()[0]
    except Exception:  # noqa: BLE001 - database from before migration 0014
        board_waiting, board_done = [], 0

    if questions:
        focus = f"Answer the {questions[0]['role']}'s question on \"{questions[0]['goal'][:60]}\" so the run can continue."
    elif board_waiting:
        focus = f"{len(board_waiting)} board card(s) wait on you, starting with \"{board_waiting[0]['title'][:60]}\"."
    elif handoff:
        focus = f"Pick up where you left off: {handoff[0][:140]}"
    elif stuck:
        focus = f"Unblock run \"{stuck[0]['goal'][:60]}\" ({stuck[0]['status']})."
    elif threads:
        focus = f"Move forward: {threads[0]['content'][:120]}"
    elif conflicts:
        focus = "Review memories that need your decision."
    else:
        focus = "Nothing open. Capture a new idea with `kbos brainstorm`."
    return {
        "date": datetime.now().strftime("%A %d %B %Y"),
        "suggested_focus": focus,
        "handoff": {"note": handoff[0], "at": handoff[1]} if handoff else None,
        "insights": insights,
        "claims_to_review": review,
        "decisions_due": decisions_due,
        "board_waiting": board_waiting,
        "board_done_by_agents": board_done,
        "spend": _spend(mem),
        "open_threads": threads,
        "pending_questions": questions,
        "needs_review": conflicts,
        "blocked_runs": stuck,
        "active_runs": running,
        "finished_last_24h": finished,
        "recent_memories": mem.recent(days=7, limit=10),
        "calendar": calendar,
    }


def render_briefing(b: dict) -> str:
    out = [f"Good morning — {b['date']}", "", f"Suggested focus: {b['suggested_focus']}", ""]

    def section(title, items, fmt):
        if items:
            out.append(title)
            out.extend("  " + fmt(i) for i in items)
            out.append("")

    if b.get("handoff"):
        out += ["Yesterday you handed off:", "  " + b["handoff"]["note"], ""]
    section("Calendar today:", b["calendar"], lambda e: f"{e['start'][11:16]} {e['title']}")
    section("New insights (from sleep):", b.get("insights", []), lambda i: f"[{i['kind']}] {i['title']}")
    section("Claims waiting for your review:", b.get("claims_to_review", []), lambda c: f"{c['id']}  {c['statement'][:90]}")
    section(f"{len(b.get('decisions_due', []))} decision(s) due for review (how did it turn out?):", b.get("decisions_due", []),
            lambda d: f"{d['id']}  {d['title'][:90]}")
    sp = b.get("spend") or {}
    if sp.get("cost_usd") or sp.get("tokens"):
        cap = f" of ${sp['daily_usd']:.2f}" if sp.get("daily_usd") else ""
        out += [f"Spend (24 h): ${sp['cost_usd']:.2f}{cap} · {sp['tokens']:,} tokens"
                + (f" — background work PAUSED ({sp['over']})" if sp.get("over") else "")
                + ("" if sp.get("daily_usd") or sp.get("daily_tokens") else " (no daily cap: [budget] in settings.toml)"), ""]
    if b.get("board_waiting") or b.get("board_done_by_agents"):
        out += [f"Board: {len(b.get('board_waiting', []))} card(s) waiting on you · {b.get('board_done_by_agents', 0)} done by agents "
                "since yesterday (kbos board)"]
        out.extend(f"  {c['id']}  {c['title'][:90]}" for c in b.get("board_waiting", [])[:8])
        out.append("")
    section("Questions waiting for you:", b["pending_questions"], lambda q: f"[{q['run_id']}] {q['question']}")
    section("Open threads:", b["open_threads"], lambda t: f"{t['id']}  {t['content']}")
    section("Blocked / failed runs:", b["blocked_runs"], lambda r: f"{r['id']}  {r['goal'][:70]} ({r['status']})")
    section("Running:", b["active_runs"], lambda r: f"{r['id']}  {r['goal'][:70]} ({r['stage']})")
    section("Finished since yesterday:", b["finished_last_24h"], lambda r: f"{r['id']}  {r['goal'][:70]}")
    section("Needs your review (memory):", b["needs_review"], lambda m: f"{m['id']}  [{m['status']}] {m['content']}")
    section("Recently remembered:", b["recent_memories"], lambda m: f"[{m['kind']}] {m['content']}")
    return "\n".join(out).rstrip()


def _spend(mem) -> dict:
    """Model spend over the last 24 h and the daily cap (budget.py), for the briefing line."""
    try:
        from ..budget import spent
        s = spent(mem.db.conn)
    except Exception:  # noqa: BLE001
        return {}
    b = mem.settings.budget
    over = None
    if b.daily_usd and s["cost_usd"] >= b.daily_usd:
        over = f"${s['cost_usd']:.2f} ≥ ${b.daily_usd:.2f}"
    elif b.daily_tokens and s["tokens"] >= b.daily_tokens:
        over = f"{s['tokens']:,} ≥ {b.daily_tokens:,} tokens"
    return {**s, "daily_usd": b.daily_usd, "daily_tokens": b.daily_tokens, "over": over}
