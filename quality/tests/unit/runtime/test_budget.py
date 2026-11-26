"""The daily spend cap: background work pauses once the last 24 h of model use reaches it; chat keeps working."""

from __future__ import annotations

from kbos import budget
from kbos.runtime import scheduler
from kbos.storage import activity


def spend(svc, usd=0.0, tokens=0):
    activity(svc.db.conn, "usage", "test call", {"role": "writer", "cost_usd": usd, "tokens_in": tokens, "tokens_out": 0})
    budget.forget_cache()


def test_no_cap_never_pauses(services):
    spend(services, usd=999, tokens=10**9)
    assert budget.over(services) is None


def test_dollar_cap_pauses_workers_and_resumes(services):
    services.settings.budget.daily_usd = 1.0
    scheduler.create_run(services, "anything")
    spend(services, usd=0.4)
    assert budget.over(services) is None and scheduler.claim_next(services, "w") is not None
    scheduler.create_run(services, "another")
    spend(services, usd=0.7)
    assert "spend cap" in budget.over(services)
    assert scheduler.claim_next(services, "w") is None                      # queued work waits, nothing is lost
    assert any("Background work paused" in e["message"] for e in services.events.recent(10))
    services.settings.budget.daily_usd = 5.0
    budget.forget_cache()
    assert scheduler.claim_next(services, "w") is not None


def test_token_cap_counts_free_providers(services):
    services.settings.budget.daily_tokens = 1000
    spend(services, tokens=1500)                                            # $0 on paper, still counted
    assert "token cap" in budget.over(services)


def test_today_shows_the_spend(services):
    services.settings.budget.daily_usd = 2.0
    spend(services, usd=2.5, tokens=100)
    from kbos.memory.reports.briefing import render_briefing
    text = render_briefing(services.memory.today())
    assert "Spend (24 h): $2.50 of $2.00" in text and "PAUSED" in text
