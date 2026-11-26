"""Start-of-day briefing: recent memory, open threads, what's blocked, today's calendar, one suggested focus."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from ...storage import rows


def _today_start() -> str:
    local = datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)
    return local.astimezone(timezone.utc).isoformat(timespec="seconds")


def daily_loop(conn, waiting_on_you: int) -> list[dict]:
    """The 5-minute daily loop that makes the brain yours, ticked off from what really happened today (local day)."""
    since = _today_start()

    def n(sql: str, *p) -> int:
        try:
            return conn.execute(sql, (since, *p)).fetchone()[0] or 0
        except Exception:  # noqa: BLE001 - a table from a later migration
            return 0
    asked = n("SELECT COUNT(*) FROM events WHERE type='usage' AND created_at >= ? AND json_extract(data,'$.persona')='chat'")
    rated = n("SELECT COUNT(*) FROM episodes WHERE kind='answer' AND created_at >= ? AND outcome IN ('good','bad')")
    taught = n("SELECT COUNT(*) FROM memories m WHERE m.created_at >= ? AND m.kind != 'handoff' AND m.status IN ('active','proposed') "
               "AND EXISTS (SELECT 1 FROM memory_sources s WHERE s.memory_id = m.id AND s.source_type = 'user')")   # you, not the board or sleep
    decided = n("SELECT COUNT(*) FROM decisions WHERE updated_at >= ?")
    handoff = n("SELECT COUNT(*) FROM memories WHERE kind='handoff' AND created_at >= ?")
    return [
        {"key": "ask", "label": "Ask your brain something", "done": asked > 0, "count": asked,
         "how": "the chat box, or kbos ask \"…\"; open the [S1] sources"},
        {"key": "rate", "label": "Rate an answer: right or wrong", "done": rated > 0, "count": rated,
         "how": "👍 / 👎 under an answer, or kbos feedback <answer id> good|bad \"what's true\""},
        {"key": "teach", "label": "Teach it one thing about you or your work", "done": taught > 0, "count": taught,
         "how": "kbos remember \"…\" (then kbos trust the ones that matter)"},
        {"key": "decide", "label": "Record or review a decision", "done": decided > 0, "count": decided,
         "how": "kbos decide add, or kbos decide outcome <id> when you know how it went"},
        {"key": "clear", "label": "Clear what waits on you", "done": waiting_on_you == 0, "count": waiting_on_you,
         "how": "answer the run questions and Waiting cards listed below"},
        {"key": "handoff", "label": "Write tonight's handoff", "done": handoff > 0, "count": handoff,
         "how": "the Handoff box below, or kbos handoff \"what I did / what's next\""},
    ]


def build_briefing(mem, scope: str | None = None) -> dict:
    """scope ("project:KBOS", from the folder you work in): leave out what belongs to another project or client.
    General items stay. None or 'global' = everything."""
    from ...session_brief import belongs_elsewhere
    conn = mem.db.conn
    away = lambda label: belongs_elsewhere(label, scope)  # noqa: E731
    try:   # a run belongs to the project of the board card that started it
        run_project = dict(conn.execute("SELECT run_id, project FROM board_tasks WHERE run_id IS NOT NULL").fetchall())
    except Exception:  # noqa: BLE001 - database from before migration 0014
        run_project = {}
    here = lambda items, key="id": [i for i in items if not away(run_project.get(i[key]))]  # noqa: E731
    mine = lambda items: [i for i in items if not away(i.get("scope")) and not away(i.get("project"))]  # noqa: E731
    day_ago = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(timespec="seconds")
    threads = rows(conn.execute(
        "SELECT * FROM memories WHERE status='active' AND kind IN ('thread','commitment') ORDER BY pinned DESC, created_at ASC LIMIT 200").fetchall())
    threads = mine(threads)[:20]
    waiting = mine(rows(conn.execute(      # oldest first: the item waiting longest is the one a growing backlog hides
        "SELECT * FROM memories WHERE status IN ('conflict','proposed') ORDER BY created_at ASC LIMIT 500").fetchall()))
    conflicts = waiting[:10]
    oldest_days = ((datetime.now(timezone.utc) - datetime.fromisoformat(waiting[0]["created_at"].replace("Z", "+00:00"))).days
                   if waiting else 0)
    backlog = {"waiting": len(waiting), "oldest_days": oldest_days}
    questions = rows(conn.execute(
        """SELECT t.id AS task_id, t.run_id, t.role, t.question, r.goal FROM tasks t JOIN runs r ON r.id=t.run_id
           WHERE t.status='awaiting_input' ORDER BY t.updated_at""").fetchall())
    questions = here(questions, "run_id")
    stuck = rows(conn.execute("SELECT id, goal, status, stage, error FROM runs WHERE status IN ('blocked','failed') ORDER BY updated_at DESC LIMIT 10").fetchall())
    running = rows(conn.execute("SELECT id, goal, status, stage FROM runs WHERE status IN ('queued','running') ORDER BY created_at").fetchall())
    finished = rows(conn.execute("SELECT id, goal, finished_at FROM runs WHERE status='done' AND finished_at >= ? ORDER BY finished_at DESC",
                                 (day_ago,)).fetchall())
    stuck, running, finished = here(stuck), here(running), here(finished)
    calendar = []
    try:
        from ...tools.calendar import events_for_day
        calendar = events_for_day(mem.db, mem.settings)
    except Exception:  # noqa: BLE001 - calendar is optional in the briefing
        pass

    three_days = (datetime.now(timezone.utc) - timedelta(days=3)).isoformat(timespec="seconds")
    handoff = conn.execute("SELECT content, created_at FROM memories WHERE kind='handoff' AND status='active' AND created_at >= ? "
                           "ORDER BY created_at DESC LIMIT 1", (three_days,)).fetchone()
    try:   # the brain's learned layer (M9/M10): new insights and claims that wait for you
        insights = mine(rows(conn.execute(
            "SELECT id, kind, title, body, scope FROM insights WHERE status='new' ORDER BY id DESC LIMIT 50").fetchall()))[:5]
        review = rows(conn.execute(
            "SELECT id, statement, reason, source_ids FROM claims WHERE status='needs_review' ORDER BY updated_at DESC LIMIT 50").fetchall())
        review = [c for c in review if not scope or not _claim_elsewhere(conn, c["source_ids"], away)][:5]
    except Exception:  # noqa: BLE001 - database from before migration 0005
        insights, review = [], []
    try:   # decision records whose review date has come (memory/decisions.py)
        from ..semantic.decisions import Decisions
        decisions_due = Decisions(mem).due()
    except Exception:  # noqa: BLE001 - database from before migration 0013
        decisions_due = []
    try:   # research questions past their time limit, and the open queue (semantic/unknowns.py, M35)
        from ..semantic import unknowns as _unk
        unknowns_overdue = mine(_unk.overdue(conn))
        unknowns_open = conn.execute("SELECT COUNT(*) FROM unknowns WHERE status='open'").fetchone()[0]
    except Exception:  # noqa: BLE001 - database from before migration 0022
        unknowns_overdue, unknowns_open = [], 0
    try:   # the shared board (board/): cards waiting on you, and cards agents finished since yesterday
        owner = (conn.execute("SELECT name FROM people WHERE role='owner' ORDER BY created_at LIMIT 1").fetchone() or ["you"])[0]
        board_waiting = mine(rows(conn.execute(
            "SELECT id, title, project FROM board_tasks WHERE status='waiting' AND labels LIKE ? ORDER BY updated_at",
            (f'%"waiting-on:{owner}"%',)).fetchall()))
        board_done = conn.execute("SELECT COUNT(*) FROM board_tasks WHERE status='done' AND run_id IS NOT NULL AND done_at >= ?",
                                  (day_ago,)).fetchone()[0]
    except Exception:  # noqa: BLE001 - database from before migration 0014
        board_waiting, board_done = [], 0

    from ..metamemory.confirm import due as _due   # facts nobody confirmed in a long time (M60): still true?
    still_true = mine(_due(conn, mem.settings.memory.confirm_after_days, limit=50))[:10]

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
        "scope": scope if scope and scope != "global" else "",
        "suggested_focus": focus,
        "daily_loop": daily_loop(conn, len(questions) + len(board_waiting)),
        "handoff": {"note": handoff[0], "at": handoff[1]} if handoff else None,
        "insights": insights,
        "claims_to_review": review,
        "decisions_due": decisions_due,
        "unknowns_overdue": unknowns_overdue,
        "unknowns_open": unknowns_open,
        "board_waiting": board_waiting,
        "board_done_by_agents": board_done,
        "spend": _spend(mem),
        "open_threads": threads,
        "pending_questions": questions,
        "needs_review": conflicts,
        "review_backlog": backlog,
        "still_true": still_true,
        "blocked_runs": stuck,
        "active_runs": running,
        "finished_last_24h": finished,
        "recent_memories": mine(mem.recent(days=7, limit=50))[:10],
        "calendar": calendar,
    }


def _claim_elsewhere(conn, source_ids: str, away) -> bool:
    """A claim belongs elsewhere when every memory it stands on does."""
    import json
    try:
        ids = json.loads(source_ids or "[]")
        got = conn.execute(f"SELECT scope, project FROM memories WHERE id IN ({','.join('?' * len(ids))})", ids).fetchall() if ids else []
    except Exception:  # noqa: BLE001 - a malformed list: keep the claim
        return False
    return bool(got) and all(away(r[0]) or away(r[1]) for r in got)


def render_briefing(b: dict) -> str:
    out = [f"Good morning — {b['date']}"
           + (f" · {b['scope']} and general items (ask for all to see every project)" if b.get("scope") else ""),
           "", f"Suggested focus: {b['suggested_focus']}", ""]
    if b.get("daily_loop"):
        loop = b["daily_loop"]
        out.append(f"Today's loop ({sum(x['done'] for x in loop)}/{len(loop)}):")
        out += [f"  [{'x' if x['done'] else ' '}] {x['label']}" + ("" if x["done"] else f"  ({x['how']})") for x in loop]
        out.append("")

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
                + ("" if sp.get("daily_usd") or sp.get("daily_tokens") else " (no daily cap: [budget] in settings.toml)")
                + (f" · {sp['cache_hit_rate']:.0%} of {sp['questions']} questions from the cache, {sp['cheap_share']:.0%} on the cheap model"
                   if sp.get("questions") else ""), ""]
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
    bl = b.get("review_backlog") or {}
    head = (f"Needs your review (memory): {bl['waiting']} waiting, oldest {bl['oldest_days']} day(s) (oldest first):"
            if bl.get("waiting") else "Needs your review (memory):")
    section(head, b["needs_review"], lambda m: f"{m['id']}  [{m['status']}] {m['content']}")
    section("Still true? (not confirmed in a long time; kbos memory confirm <id>, or kbos correct <id> \"…\"):",
            b.get("still_true", []), lambda m: f"{m['id']}  [{m['kind']}] {m['content'][:90]} (last confirmed {m['last_confirmed'][:10]})")
    section("Recently remembered:", b["recent_memories"], lambda m: f"[{m['kind']}] {m['content']}")
    return "\n".join(out).rstrip()


def _spend(mem) -> dict:
    """Model spend over the last 24 h and the daily cap (budget.py), for the briefing line."""
    try:
        from ...budget import spent
        s = spent(mem.db.conn)
    except Exception:  # noqa: BLE001
        return {}
    b = mem.settings.budget
    over = None
    if b.daily_usd and s["cost_usd"] >= b.daily_usd:
        over = f"${s['cost_usd']:.2f} ≥ ${b.daily_usd:.2f}"
    elif b.daily_tokens and s["tokens"] >= b.daily_tokens:
        over = f"{s['tokens']:,} ≥ {b.daily_tokens:,} tokens"
    try:
        from ...knowledge.cache import stats
        c = stats(mem.db.conn, hours=24)
    except Exception:  # noqa: BLE001
        c = {}
    return {**s, "daily_usd": b.daily_usd, "daily_tokens": b.daily_tokens, "over": over,
            "cache_hit_rate": c.get("cache_hit_rate", 0.0), "cheap_share": c.get("cheap_share", 0.0), "questions": c.get("questions", 0)}
