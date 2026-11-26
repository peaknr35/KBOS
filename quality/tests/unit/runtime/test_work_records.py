"""Work records (M37): a finished run becomes one searchable record (brief, deliverable, rubric verdicts), a failed
one doesn't, every verification's rubric verdicts are kept, and the next similar task's workers see the past work."""

from __future__ import annotations

import asyncio

from kbos.memory.episodic import work
from kbos.runtime import scheduler, teams
from kbos.runtime.worker import worker_main
from tests.unit.runtime.test_teams import _svc


def _finish(svc, run_id, rounds=20):
    for _ in range(rounds):
        asyncio.run(worker_main(svc, once=True, poll=0.01, worker_id="t"))
        if scheduler.get_run(svc, run_id)["status"] in ("done", "failed", "blocked"):
            break
    return scheduler.get_run(svc, run_id)


def test_a_finished_run_becomes_one_searchable_record(tmp_path):
    svc = _svc(tmp_path)
    run = teams.launch(svc, "mini", {"topic": "plumbers"})
    assert _finish(svc, run["id"])["status"] == "done"
    rec = work.get(svc.db.conn, run["id"])
    assert rec and rec["outcome"] == "passed" and rec["team"] == "mini" and rec["kind"] == "team"
    assert "scout.md" in rec["files"] and rec["document_id"]
    doc = svc.db.conn.execute("SELECT collection, source FROM documents WHERE id=?", (rec["document_id"],)).fetchone()
    assert tuple(doc) == ("work", "work")
    assert work.capture(svc, run["id"])["id"] == rec["id"]                      # idempotent
    hits = work.similar(svc, "notes about plumbers")
    assert [h["run_id"] for h in hits] == [run["id"]]


def test_a_failed_run_is_not_captured(tmp_path):
    svc = _svc(tmp_path)
    run = teams.launch(svc, "mini", {"topic": "plumbers"})
    scheduler._finish_run(svc, run["id"], "failed", "gave up", "test")
    assert work.get(svc.db.conn, run["id"]) is None


def test_verdicts_come_from_rubric_issues(services):
    issues = [{"type": "requirement", "detail": "rubric voice: uses jargon in the opening line"},
              {"type": "citation", "detail": "S3 doesn't support the claim"}]
    v = work.record_verdicts(services.db.conn, "run_x", ["voice", "completeness"], issues)
    assert v == [{"rubric": "voice", "passed": False, "detail": "rubric voice: uses jargon in the opening line"},
                 {"rubric": "completeness", "passed": True, "detail": ""}]
    assert services.db.conn.execute("SELECT COUNT(*) FROM rubric_verdicts WHERE run_id='run_x'").fetchone()[0] == 2
    g = work.record_grade(services.db.conn, None, "principles", "Verdict: FAIL — claims without sources")
    assert g["passed"] is False and work.record_grade(services.db.conn, None, "principles", "PASS")["passed"] is True


def test_rubric_health_names_repeated_misses_and_silent_rubrics(services):
    conn = services.db.conn
    for _ in range(3):
        work.record_verdicts(conn, None, ["voice"], [{"detail": "rubric voice: opens with a cliché"}])
    for _ in range(5):
        work.record_verdicts(conn, None, ["completeness"], [])
    h = {x["rubric"]: x for x in work.rubric_health(conn)}
    assert h["voice"]["failed"] == 3 and "same miss" in h["voice"]["status"]
    assert "never fails" in h["completeness"]["status"]


def test_the_next_similar_task_sees_past_work(tmp_path):
    svc = _svc(tmp_path)
    first = teams.launch(svc, "mini", {"topic": "plumbers"})
    assert _finish(svc, first["id"])["status"] == "done"
    second = teams.launch(svc, "mini", {"topic": "plumbers"})
    _finish(svc, second["id"])
    manifests = [svc.artifacts.read_json(a["id"]) for a in svc.artifacts.for_run(second["id"], "manifest")]
    assert any(first["id"] in (m.get("past_work_runs") or []) for m in manifests)
