"""Bad news is visible (systems audit, leverage point #6): failures that used to stay silent now say so.

- The review backlog shows its size and the age of its oldest item, oldest first (it used to show the 10 newest).
- A spend count that breaks pauses paid work and logs it (it used to switch both caps off without a word).
- Doctor reads the nightly sync's last result (a task that failed every night used to read as healthy)."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from kbos import budget
from kbos.cli.doctor import OK, WARN, sync_result
from kbos.memory.reports.briefing import build_briefing, render_briefing


def test_backlog_shows_size_and_oldest_first(services):
    services.memory.remember("I live in Lisbon", kind="fact")
    old = services.memory.remember("I live in Porto", kind="fact", source=("claude", "mcp:cursor"))
    services.memory.remember("I live in Braga", kind="fact", source=("claude", "mcp:codex"))
    ten_days = (datetime.now(timezone.utc) - timedelta(days=10)).isoformat(timespec="seconds")
    services.db.conn.execute("UPDATE memories SET created_at=? WHERE id=?", (ten_days, old.memory_id))
    b = build_briefing(services.memory)
    assert b["review_backlog"]["waiting"] >= 2 and b["review_backlog"]["oldest_days"] >= 10
    assert b["needs_review"][0]["id"] == old.memory_id               # the oldest is first, not hidden
    assert "oldest 10 day(s)" in render_briefing(b)


def test_broken_spend_count_pauses_paid_work_and_logs(services, monkeypatch, caplog):
    services.settings.budget.daily_usd = 1.0
    services.settings.budget.hard_daily_usd = 5.0
    budget._cache.clear()

    def boom(_svc):
        raise RuntimeError("events table unreadable")
    monkeypatch.setattr(budget, "status", boom)
    with caplog.at_level(logging.WARNING, logger="kbos.budget"):
        assert "can't be counted" in (budget.over(services) or "")
        assert "can't be counted" in (budget.over_hard(services) or "")
    assert "spend count failed" in caplog.text


def test_budget_off_still_means_off(services):
    services.settings.budget.daily_usd = 0
    services.settings.budget.daily_tokens = 0
    services.settings.budget.hard_daily_usd = 0
    assert budget.over(services) is None and budget.over_hard(services) is None


def test_sync_result_reads_the_last_run():
    ok = "Last Run Time:   11/09/2026 2:00:01 AM\nLast Result:     0\n"
    failed = "Last Run Time:   11/10/2026 4:40:16 AM\nLast Result:     -2147020576\n"
    never = "Last Run Time:   N/A\nLast Result:     267011\n"
    assert sync_result(ok)[0] == OK
    level, detail = sync_result(failed)
    assert level == WARN and "0x800710E0" in detail and "FAILED" in detail
    assert sync_result(never) == (WARN, "it has never run yet")
    assert sync_result("garbage")[0] == WARN


def test_retention_runs_once_a_day_on_its_own(services):
    from kbos.memory.loop.consolidate import maintain_if_due
    old = (datetime.now(timezone.utc) - timedelta(days=200)).isoformat(timespec="seconds")
    services.db.conn.execute("INSERT INTO events (run_id, type, message, data, created_at) VALUES ('_system','tool','old','{}',?)", (old,))
    first = maintain_if_due(services)
    assert first is not None and first.get("events_deleted", 0) >= 1
    assert maintain_if_due(services) is None                       # not again within the day
    row = services.db.conn.execute("SELECT message FROM events WHERE type='maintenance'").fetchone()
    assert row and row[0].startswith("retention applied:")


def test_doctor_warns_when_trust_level_is_unset(services):
    from kbos.cli.doctor import Report, _trust
    services.settings.memory.trust_level = ""
    services.settings.memory.auto_accept = True
    r = Report(quiet=True)
    _trust(r, services.settings)
    assert r.rows[-1][0] == WARN and '"auto"' in r.rows[-1][2]
    services.settings.memory.trust_level = "review"
    _trust(r, services.settings)
    assert r.rows[-1][0] == OK and r.rows[-1][2].startswith("review")
