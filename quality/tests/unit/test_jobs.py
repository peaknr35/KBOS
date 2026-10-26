"""Background jobs: visible progress events, one at a time, stale locks recovered."""

from __future__ import annotations

import threading
import time

from kbos.jobs import Job, current_jobs


def test_job_reports_start_progress_done(services):
    with Job(services, "Import test", total=3, unit="files") as job:
        for i in range(3):
            job.progress(i + 1, current=f"file{i}.md", force=True)
        job.log("3 new")
    jobs = current_jobs(services.db.conn)
    assert len(jobs) == 1 and jobs[0]["status"] == "done" and jobs[0]["done"] == 3 and jobs[0]["total"] == 3
    statuses = [e["data"]["status"] for e in services.events.since("_system") if e["type"] == "job"]
    assert statuses[0] == "started" and statuses[-1] == "done" and "progress" in statuses


def test_failed_job_is_reported_and_releases_the_lock(services):
    try:
        with Job(services, "Broken"):
            raise RuntimeError("disk gone")
    except RuntimeError:
        pass
    assert current_jobs(services.db.conn)[0]["status"] == "failed"
    with Job(services, "Next"):   # lock was released
        pass


def test_second_job_waits_for_the_first(services):
    order = []

    def first():
        with Job(services, "First"):
            order.append("first-start")
            time.sleep(1.0)
            order.append("first-end")

    t = threading.Thread(target=first)
    t.start()
    time.sleep(0.2)
    with Job(services, "Second"):
        order.append("second-start")
    t.join()
    assert order == ["first-start", "first-end", "second-start"]
    assert any(e["data"]["status"] == "waiting" for e in services.events.since("_system") if e["type"] == "job")


def test_lock_left_by_a_dead_process_is_taken_over(services):
    lock = services.settings.data_dir / "job.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    lock.write_text("999999\nOld crashed job\n", encoding="utf-8")
    with Job(services, "After crash"):
        pass
    assert not lock.exists()


def test_import_reports_progress_per_file(services, tmp_path):
    folder = tmp_path / "notes"
    folder.mkdir()
    for i in range(3):
        (folder / f"n{i}.md").write_text(f"# Note {i}\n\nText {i}.", encoding="utf-8")
    seen = []
    services.knowledge.ingest_path(folder, progress=lambda i, n, f: seen.append((i, n)))
    assert seen == [(0, 3), (1, 3), (2, 3)]
