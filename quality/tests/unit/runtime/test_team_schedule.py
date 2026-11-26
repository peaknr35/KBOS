"""M26: scheduled teams fire once per slot, never twice after a restart, and skip under the daily cap or while busy."""

from __future__ import annotations

from datetime import datetime

import pytest

from kbos.runtime import teams
from tests.unit.runtime.test_teams import _svc

MON_9 = datetime(2026, 10, 26, 9, 0)        # a Monday


def test_parse_and_last_slot():
    assert teams.last_slot("mon 08:00", MON_9) == datetime(2026, 10, 26, 8, 0)
    assert teams.last_slot("mon 08:00", datetime(2026, 10, 26, 7, 59)) == datetime(2026, 10, 19, 8, 0)
    assert teams.last_slot("daily 07:30", MON_9) == datetime(2026, 10, 26, 7, 30)
    assert teams.last_slot("weekdays 09:00", datetime(2026, 11, 1, 12)) == datetime(2026, 10, 30, 9, 0)  # Sun → Fri
    assert teams.last_slot("1st 09:00", datetime(2026, 10, 29, 12)) == datetime(2026, 10, 1, 9, 0)
    for bad in ("monday", "mon 25:00", "31st 09:00", "every day"):
        with pytest.raises(teams.TeamError):
            teams.parse_when(bad)


def test_schedule_fires_once_per_slot(tmp_path):
    svc = _svc(tmp_path)
    teams.set_schedule(svc.settings, "mini", "mon 08:00", {"topic": "plumbers"}, at=datetime(2026, 10, 20, 12))
    assert teams.tick(svc, at=datetime(2026, 10, 25, 12)) == []                 # Sunday: nothing due yet
    first = teams.tick(svc, at=MON_9)
    assert len(first) == 1 and first[0]["run_id"]
    assert teams.schedules(svc.settings)["mini"]["last_run_id"] == first[0]["run_id"]
    assert teams.tick(svc, at=datetime(2026, 10, 26, 9, 1)) == []               # same slot, later (or after a restart)


def test_new_schedule_never_fires_at_once(tmp_path):
    svc = _svc(tmp_path)
    teams.set_schedule(svc.settings, "mini", "daily 07:00", {"topic": "x"}, at=MON_9)
    assert teams.tick(svc, at=datetime(2026, 10, 26, 9, 5)) == []               # today's 07:00 was before it existed


def test_schedule_needs_its_vars_up_front(tmp_path):
    svc = _svc(tmp_path)
    with pytest.raises(teams.TeamError, match="needs: topic"):
        teams.set_schedule(svc.settings, "mini", "mon 08:00", {})


def test_skips_over_the_daily_cap_and_while_busy(tmp_path, monkeypatch):
    svc = _svc(tmp_path)
    teams.set_schedule(svc.settings, "mini", "daily 08:00", {"topic": "x"}, at=datetime(2026, 10, 20))
    import kbos.budget as budget
    monkeypatch.setattr(budget, "over", lambda svc: "daily cap $1.00 reached")
    r = teams.tick(svc, at=MON_9)
    assert r == [{"team": "mini", "skipped": "daily cap $1.00 reached"}]
    monkeypatch.setattr(budget, "over", lambda svc: None)
    run = teams.launch(svc, "mini", {"topic": "x"})                             # still going
    r = teams.tick(svc, at=datetime(2026, 10, 27, 9))
    assert r[0]["skipped"] == f"still running {run['id']}"


def test_schedules_off_means_nothing_fires(tmp_path):
    svc = _svc(tmp_path, teams={"schedules": False})
    teams.set_schedule(svc.settings, "mini", "daily 08:00", {"topic": "x"}, at=datetime(2026, 10, 20))
    assert teams.tick(svc, at=MON_9) == []
    teams.set_schedule(svc.settings, "mini", None)
    assert teams.schedules(svc.settings) == {}
