"""M27: saved lessons and objectives — the self-upgrade loop that compounds only what the owner approved."""

from __future__ import annotations

import json

import pytest

from kbos.memory.procedural import lessons as L
from kbos.runtime import scheduler, teams
from kbos.runtime.worker import worker_main
from tests.unit.runtime.test_teams import TEAM, _svc


def _prompts(svc, run_id):
    """Every manifest saved for a run (the exact context each call got)."""
    out = []
    for a in svc.artifacts.for_run(run_id):
        if a["kind"] == "manifest":
            out.append(svc.artifacts.read_json(a["id"]))
    return out


async def _drain(svc, run_id, n=10):
    for _ in range(n):
        await worker_main(svc, once=True, poll=0.01, worker_id="t")
        if scheduler.get_run(svc, run_id)["status"] in ("done", "failed", "blocked"):
            return


def test_scope_and_order(tmp_path):
    svc = _svc(tmp_path)
    c = svc.db.conn
    a = L.add(c, "Cite the pricing page.", "all")
    w = L.add(c, "Lead with the numbers.", "writer")
    t = L.add(c, "Use British spelling.", "team:mini")
    L.add(c, "Only for coders.", "coder")
    p = L.add(c, "A proposed rule.", "writer", status="proposed")
    got = [x["id"] for x in L.for_task(c, svc.settings, "writer", team="mini")]
    assert got == [t["id"], w["id"], a["id"]] and p["id"] not in got           # most specific first, proposed never
    assert L.norm_scope("@code-reviewer") == "specialist:code-reviewer"
    with pytest.raises(L.LessonError):
        L.add(c, "x", "nonsense scope!")
    assert L.add(c, "Cite the pricing page.", "all")["id"] == a["id"]          # no duplicates
    svc.settings.lessons.max_in_prompt = 1
    assert len(L.for_task(c, svc.settings, "writer", team="mini")) == 1


async def test_active_lessons_reach_the_prompt_and_are_counted(tmp_path):
    svc = _svc(tmp_path)
    c = svc.db.conn
    keep = L.add(c, "Always name the city in the first line.", "team:mini")
    drop = L.add(c, "Never mention competitors.", "team:mini", status="proposed")
    run = teams.launch(svc, "mini", {"topic": "plumbers"})
    await _drain(svc, run["id"])
    manifests = _prompts(svc, run["id"])
    assert manifests and all(keep["id"] in m["lesson_ids"] for m in manifests if m["role"] != "verifier")
    assert not any(drop["id"] in m["lesson_ids"] for m in manifests)           # proposed = not used
    assert L.get(c, keep["id"])["uses"] >= 2
    L.set_status(c, keep["id"], "retired")                                     # the rollback
    assert L.for_task(c, svc.settings, "researcher", team="mini") == []


def test_kbos_rules_come_first_then_the_lessons(tmp_path):     # M50: the stable, cacheable part leads
    from kbos.context.compiler import compile_context
    from kbos.runtime.ctx import TaskCtx
    from kbos.runtime.personas import get_persona
    svc = _svc(tmp_path)
    L.add(svc.db.conn, "Lead with the numbers.", "writer")
    L.add(svc.db.conn, "Ship the public release by Nov 30", kind="objective")
    run = scheduler.create_run(svc, "x goal here")
    ctx = TaskCtx(svc=svc, run=run, task={"id": "t1", "role": "writer", "input": {}}, persona=get_persona(None, "writer"), provider_name="stub")
    system, _, manifest = compile_context(ctx, "task", "shape", "")
    assert system.index("# Evidence rules") < system.index("## How to reply") < system.index("# Lessons from the owner")
    assert system.startswith(system[:manifest["cache_prefix_chars"]]) and "# Lessons" not in system[:manifest["cache_prefix_chars"]]
    assert "objectives" not in system                                          # objectives are for the director
    ctx = TaskCtx(svc=svc, run=run, task={"id": "t2", "role": "director", "input": {}}, persona=get_persona(None, "director"), provider_name="stub")
    system, _, _ = compile_context(ctx, "task", "shape", "")
    assert "Ship the public release by Nov 30" in system


def test_repeated_issues_propose_a_lesson_only_after_threshold(tmp_path):
    svc = _svc(tmp_path)
    c = svc.db.conn
    issue = [{"type": "requirement", "detail": "The report never ranks what to publish first."}]
    assert L.note_issues(c, svc.settings, "team:mini", issue, "run_a", "verifier") == []
    assert L.note_issues(c, svc.settings, "team:mini", issue, "run_a", "verifier") == []     # same run twice: once
    assert L.note_issues(c, svc.settings, "team:mini", issue, "run_b", "verifier") == []
    got = L.note_issues(c, svc.settings, "team:mini", issue, "run_c", "verifier")
    assert len(got) == 1 and got[0]["status"] == "proposed" and json.loads(got[0]["evidence"])["runs"] == ["run_a", "run_b", "run_c"]
    assert [x["id"] for x in L.to_review(c)] == [got[0]["id"]]
    assert L.note_issues(c, svc.settings, "team:mini", [{"type": "citation", "detail": "x [S1]"}] * 3, "run_d", "v") == []


async def test_revise_keep_saves_a_lesson(tmp_path):
    svc = _svc(tmp_path, team=TEAM)
    run = teams.launch(svc, "mini", {"topic": "plumbers"})
    await _drain(svc, run["id"])
    assert scheduler.get_run(svc, run["id"])["status"] == "done"
    scheduler.revise_run(svc, run["id"], "Put the price in the first paragraph.", keep=True)
    got = L.listing(svc.db.conn, "lesson", "active")
    assert got[0]["text"] == "Put the price in the first paragraph." and got[0]["scope"] == "team:mini"
    assert got[0]["source"] == "revise" and got[0]["run_id"] == run["id"]


async def test_team_from_run(tmp_path):
    svc = _svc(tmp_path)
    run = teams.launch(svc, "mini", {"topic": "plumbers"})
    await _drain(svc, run["id"])
    path = teams.team_from_run(svc, "again", run["id"])
    t = teams.get(svc.settings, "again")
    assert path.parent == svc.settings.teams_dir and t["source"] == "yours"
    assert [(s["label"], s["role"]) for s in t["seats"]] == [("scout", "researcher"), ("drafts", "analyst")]
    assert t["seats"][0]["specialist"] == "growth-marketer" and t["seats"][1]["after"] == ["scout"]
    assert t["seats"][0]["outputs"] == ["scout.md"]
    with pytest.raises(teams.TeamError, match="already exists"):
        teams.team_from_run(svc, "again", run["id"])


def test_lessons_api(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from kbos.api.app import create_app
    monkeypatch.delenv("KBOS_API_TOKEN", raising=False)
    svc = _svc(tmp_path)
    c = TestClient(create_app(svc))
    x = c.post("/api/lessons", json={"text": "Lead with the numbers.", "scope": "writer"}).json()
    assert x["scope"] == "role:writer" and x["status"] == "active"
    assert c.post("/api/lessons", json={"text": "x", "scope": "writer"}).status_code == 422
    assert c.put(f"/api/lessons/{x['id']}", json={"status": "retired"}).json()["status"] == "retired"
    g = c.post("/api/lessons", json={"text": "Ship by Nov 30", "kind": "objective"}).json()
    assert c.get("/api/lessons?kind=objective&status=active").json()["items"][0]["id"] == g["id"]
