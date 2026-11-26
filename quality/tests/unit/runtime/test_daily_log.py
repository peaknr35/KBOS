"""M27: the Agent Daily Log — built in code from what happened, one note per day, written once per date."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from kbos.memory.reports import daily_log
from kbos.memory.procedural import lessons as L
from kbos.runtime import loop, scheduler
from kbos.runtime.worker import worker_main
from tests.unit.runtime.test_loop import BAR, TASK, _svc


async def test_the_log_says_what_happened(tmp_path):
    svc = _svc(tmp_path)
    L.add(svc.db.conn, "Lead with the reader's problem.", "loop")
    L.add(svc.db.conn, "Ship the public release by Nov 30", kind="objective")
    run = loop.create_loop(svc, TASK, BAR)
    for _ in range(4):
        await worker_main(svc, once=True, poll=0.01, worker_id="t")
    assert scheduler.get_run(svc, run["id"])["status"] == "done"
    title, body, counts = daily_log.build(svc)
    assert title == f"Daily log {datetime.now().date().isoformat()}"
    assert "**loop** Write a five-line cold email" in body and "99/100" in body and "6 file(s)" in body
    assert "used: Lead with the reader's problem." in body and "Ship the public release by Nov 30" in body
    assert "## Waiting on you\n- Nothing." in body and counts["finished"] == 1
    r = daily_log.write_daily_log(svc)
    notes = list(Path(svc.settings.wiki_dir).glob("daily/*.md"))
    assert len(notes) == 1 and r["finished"] == 1
    daily_log.write_daily_log(svc)                                            # the same day again: rewritten, not added
    assert len(list(Path(svc.settings.wiki_dir).glob("daily/*.md"))) == 1
    assert "99/100" in daily_log.latest(svc)["markdown"]


def test_written_once_per_date_after_its_time(tmp_path):
    svc = _svc(tmp_path)
    svc.settings.daily_log.at = "23:30"
    assert daily_log.tick(svc, at=datetime(2026, 10, 29, 22, 0)) is None     # not yet
    first = daily_log.tick(svc, at=datetime(2026, 10, 29, 23, 31))
    assert first and first["title"] == "Daily log 2026-10-29"
    assert daily_log.tick(svc, at=datetime(2026, 10, 29, 23, 59)) is None    # once per date, even after a restart
    assert daily_log.tick(svc, at=datetime(2026, 10, 30, 23, 45))["title"] == "Daily log 2026-10-30"
    svc.settings.daily_log.enabled = False
    assert daily_log.tick(svc, at=datetime(2026, 10, 31, 23, 45)) is None
