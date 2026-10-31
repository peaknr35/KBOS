"""Skills from repeated success (M38): three independent passes of the same shape propose one skill, two don't,
one job split three ways doesn't count, an unapproved skill is never used, and an approved one reaches the workers."""

from __future__ import annotations

import json

import pytest

from kbos.memory.procedural import skills
from kbos.storage import new_id

QUOTE = "Quote a kitchen renovation for a customer"


def _record(services, *, goal=QUOTE, day="2026-10-01", card=None, team="", outcome="passed", run=None):
    run = run or new_id("run")
    services.db.conn.execute(
        "INSERT INTO work_records (id, run_id, card_id, kind, team, title, goal, brief, done_when, deliverable_kind, outcome, "
        "rubrics, verdicts, files, decision_ids, scope, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (new_id("work"), run, card, "team" if team else "run", team, goal[:80], goal, "brief", "a priced quote the customer can sign",
         "report", outcome, json.dumps(["completeness"]), json.dumps([{"rubric": "completeness", "passed": True, "detail": ""}]),
         json.dumps(["quote.md"]), "[]", "global", f"{day}T10:00:00+00:00"))
    return run


def test_three_independent_passes_propose_one_skill(services):
    for d in ("2026-10-01", "2026-10-03", "2026-10-07"):
        _record(services, goal=f"{QUOTE} in the north district" if d == "2026-10-03" else QUOTE, day=d)
    made = skills.propose(services)
    assert len(made) == 1
    s = made[0]
    assert s["status"] == "proposed" and not s["approved"] and len(s["from_runs"]) == 3
    assert "## When to use this" in s["body"] and "## Provenance" in s["body"] and "Passes the completeness rubric" in s["body"]
    assert skills.propose(services) == []                                    # once per shape


def test_two_passes_or_one_job_split_three_ways_dont_count(services):
    _record(services, day="2026-10-01")
    _record(services, day="2026-10-02")
    _record(services, day="2026-10-02", outcome="accepted")                  # accepted with issues isn't "done well"
    assert skills.propose(services) == []
    for _ in range(3):
        _record(services, team="seo", card="card_same", day="2026-10-05")    # one card retried three times
    assert skills.propose(services) == []


def test_an_unapproved_skill_is_never_used(services):
    for i, d in enumerate(("2026-10-01", "2026-10-02", "2026-10-03")):
        _record(services, team="seo", card=f"card_{i}", day=d)
    s = skills.propose(services)[0]
    run = {"goal": "SEO posts", "spec": "kbos-team: seo"}
    from kbos.runtime.teams import TEAM_MARK
    run["spec"] = f"{TEAM_MARK} seo"
    assert skills.for_run(services.db.conn, run) == []
    skills.approve(services.db.conn, s["id"])
    used = skills.for_run(services.db.conn, run)
    assert [x["id"] for x in used] == [s["id"]] and skills.get(services.db.conn, s["id"])["uses"] == 1
    assert "Skills you approved" in skills.block(used)
    skills.edit(services, s["id"], "# SOP — SEO posts\n\n## Steps\n1. Research the keywords first, then write.")
    assert skills.for_run(services.db.conn, run) == []                       # an edit waits for approval again
    skills.retire(services.db.conn, s["id"])
    assert skills.get(services.db.conn, s["id"])["status"] == "retired"
    with pytest.raises(skills.SkillError):
        skills.approve(services.db.conn, "skill_nope")
