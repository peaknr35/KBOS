"""M67 stages that go stale: artifacts record their inputs, a replacement marks what was made from the old one stale (kept,
never deleted), the relationship check catches inputs replaced mid-task, and checks are recorded by tier."""

from __future__ import annotations

import json

from kbos.runtime import scheduler
from kbos.runtime.worker import worker_main


def _run(services):
    return scheduler.create_run(services, "What do my notes say about pricing?", approved=True)


def test_inputs_are_recorded_with_their_hash(services):
    run = _run(services)
    a = services.artifacts.save(run["id"], None, "evidence", "E", {"summary": "x"})
    b = services.artifacts.save(run["id"], None, "report", "R", {"markdown": "y"}, inputs=[a["id"]])
    row = services.db.conn.execute("SELECT inputs FROM artifacts WHERE id=?", (b["id"],)).fetchone()[0]
    assert json.loads(row) == [{"id": a["id"], "content_hash": a["content_hash"]}]


def test_a_replacement_marks_dependants_stale_down_the_chain_and_keeps_them(services):
    run = _run(services)
    ev = services.artifacts.save(run["id"], None, "evidence", "E", {"summary": "v1"})
    rep = services.artifacts.save(run["id"], None, "report", "R", {"markdown": "r"}, inputs=[ev["id"]])
    ver = services.artifacts.save(run["id"], None, "verification", "V", {"passed": True}, inputs=[rep["id"]])
    ev2 = services.artifacts.save(run["id"], None, "evidence", "E2", {"summary": "v2"})
    assert set(services.artifacts.supersede(ev["id"], ev2["id"])) == {rep["id"], ver["id"]}
    stale = {s["id"]: s for s in services.artifacts.stale(run["id"])}
    assert stale[ev["id"]]["superseded_by"] == ev2["id"] and ev["id"] in stale[rep["id"]]["stale_reason"]
    assert services.artifacts.read_json(rep["id"]) == {"markdown": "r"}          # kept as written
    assert services.artifacts.supersede(ev["id"], ev2["id"]) == []                 # marking again changes nothing


def test_the_relationship_check_names_a_replaced_or_changed_input(services):
    run = _run(services)
    a = services.artifacts.save(run["id"], None, "evidence", "E", {"summary": "x"})
    used = services.artifacts.snapshot([a["id"]])
    assert services.artifacts.relationship(used) == []
    b = services.artifacts.save(run["id"], None, "evidence", "E'", {"summary": "y"})
    services.artifacts.supersede(a["id"], b["id"])
    assert "replaced by" in services.artifacts.relationship(used)[0]
    assert "changed since" in services.artifacts.relationship([{"id": b["id"], "content_hash": "not-the-hash"}])[0]


async def test_a_run_records_checks_by_tier_and_a_rewrite_makes_the_old_verdict_stale(services):
    run = _run(services)
    for _ in range(20):
        await worker_main(services, once=True, poll=0.01, worker_id="t")
        if scheduler.get_run(services, run["id"])["status"] in ("done", "failed", "blocked", "awaiting_input"):
            break
    tiers = {json.loads(d)["tier"] for (d,) in services.db.conn.execute(
        "SELECT data FROM events WHERE run_id=? AND type='check'", (run["id"],))}
    assert {"structure", "relationship", "outcome"} <= tiers
    detail = scheduler.run_detail(services, run["id"])
    assert detail["stale"] == []                          # nothing was replaced in a clean run

    report = services.artifacts.latest(run["id"], "report")
    verdicts = [a for a in services.artifacts.for_run(run["id"], "verification")]
    writer = services.db.conn.execute("SELECT id FROM tasks WHERE run_id=? AND role='writer'", (run["id"],)).fetchone()[0]
    rewritten = services.artifacts.save(run["id"], None, "report", "Rewrite", {"markdown": "new"})
    services.artifacts.supersede(report["id"], rewritten["id"])
    stale_ids = {s["id"] for s in scheduler.run_detail(services, run["id"])["stale"]}
    assert report["id"] in stale_ids and any(v["id"] in stale_ids for v in verdicts) and writer


async def test_rerunning_a_task_replaces_its_old_result_and_flags_what_was_made_from_it(services):
    run = _run(services)
    for _ in range(20):
        await worker_main(services, once=True, poll=0.01, worker_id="t")
        if scheduler.get_run(services, run["id"])["status"] in ("done", "failed", "blocked", "awaiting_input"):
            break
    old = services.artifacts.latest(run["id"], "report")
    writer = services.db.conn.execute("SELECT id FROM tasks WHERE run_id=? AND role='writer'", (run["id"],)).fetchone()[0]
    scheduler.retry_task(services, writer)
    await worker_main(services, once=True, poll=0.01, worker_id="t")
    stale = {s["id"]: s for s in scheduler.run_detail(services, run["id"])["stale"]}
    assert stale[old["id"]]["superseded_by"]                                     # the rerun replaced it
    assert any(s["stale_reason"] for s in stale.values())                       # the verdict made from it is flagged
    assert services.db.conn.execute("SELECT COUNT(*) FROM events WHERE run_id=? AND type='artifact_stale'",
                                    (run["id"],)).fetchone()[0] >= 1
