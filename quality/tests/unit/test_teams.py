"""M26: team templates — seats with specialists, models and the files they deliver; the router line; mission control."""

from __future__ import annotations

import json

import pytest

from kbos.runtime import scheduler, teams
from kbos.runtime.worker import worker_main
from kbos.services import Services
from tests.conftest import make_settings

TEAM = """key: mini
name: Mini team
mission: "Notes about {topic}"
vars:
  topic: what it's about
  url: optional - where readers go
max_workers: 3
done_when: both files exist
constraints: [Keep it short.]
review:
  model: default
seats:
  - label: scout
    role: researcher
    specialist: growth-marketer
    model: cheap
    brief: Find what matters about {topic}. {extra}
    outputs: [scout.md]
  - label: drafts
    role: analyst
    after: [scout]
    model: stub/stub-1
    brief: Write drafts about {topic}. {extra}
    outputs: ["drafts/*.md"]
"""


def _svc(tmp_path, team: str = TEAM, **over):
    s = make_settings(tmp_path, models={"default": "stub", "cheap": "stub/stub-cheap"}, **over)
    s.teams_dir.mkdir(parents=True, exist_ok=True)
    (s.teams_dir / "mini.yaml").write_text(team, encoding="utf-8")
    svc = Services(s, db_path=tmp_path / "k.sqlite")
    svc.knowledge.ingest_text("Plumbing", "# Plumbing\n\nMost plumbers book jobs by phone and lose leads after hours.")
    return svc


def _tasks(svc, run_id):
    return [dict(r) for r in svc.db.conn.execute("SELECT * FROM tasks WHERE run_id=? ORDER BY created_at", (run_id,))]


def test_render_carries_specialist_model_and_outputs(tmp_path):
    svc = _svc(tmp_path)
    assert {"seo-team", "content-repurpose", "weekly-report", "mini"} <= set(teams.load(svc.settings))
    spec, meta = teams.render(svc.settings, teams.get(svc.settings, "mini"), {"topic": "plumbers"})
    assert [(w["label"], w["role"], w["specialist"]) for w in spec["crew"]] == [
        ("scout", "researcher", "growth-marketer"), ("drafts", "analyst", "")]
    assert spec["crew"][1]["after"] == ["scout"] and "plumbers" in spec["crew"][0]["brief"]
    assert meta["scout"] == {"model": "stub/stub-cheap", "outputs": ["scout.md"]}       # "cheap" = [models] cheap
    assert meta["drafts"]["model"] == "stub/stub-1" and meta["_review"]["model"] == ""   # "default" = the run's own
    with pytest.raises(teams.TeamError, match="needs: topic"):
        teams.render(svc.settings, teams.get(svc.settings, "mini"), {})


def test_team_cap_is_enforced(tmp_path):
    svc = _svc(tmp_path, teams={"max_workers": 1})
    with pytest.raises(teams.TeamError, match="cap is 1"):
        teams.render(svc.settings, teams.get(svc.settings, "mini"), {"topic": "x"})
    # the shipped SEO team has 5 seats: more than a one-off run's 4, within the team cap of 8
    s = make_settings(tmp_path / "b")
    spec, _ = teams.render(s, teams.get(s, "seo-team"), {"topic": "plumbers"})
    assert len(spec["crew"]) == 5


async def test_team_run_delivers_files_and_routes(tmp_path):
    svc = _svc(tmp_path)
    run = teams.launch(svc, "mini", {"topic": "plumbers"})
    assert run["kind"] == "team" and teams.team_of(run) == "mini"
    seat = json.loads(_tasks(svc, run["id"])[0]["input"])
    assert seat["specialist"] == "growth-marketer" and seat["model"] == "stub/stub-cheap" and seat["outputs"] == ["scout.md"]
    for _ in range(8):
        await worker_main(svc, once=True, poll=0.01, worker_id="t")
        if scheduler.get_run(svc, run["id"])["status"] in ("done", "failed", "blocked"):
            break
    assert scheduler.get_run(svc, run["id"])["status"] == "done"
    from kbos.tools.actions import outputs
    assert [o["path"] for o in outputs(svc, run["id"])] == ["scout.md", "drafts/01.md"]
    routed = {t["role"]: t["routed"] for t in _tasks(svc, run["id"])}
    assert routed["researcher"] == "researcher @growth-marketer · stub/stub-cheap (seat model)"
    assert routed["analyst"].endswith("stub/stub-1 (seat model)")
    board = scheduler.workers_board(svc)
    assert any(t["routed"] and t["outputs"] == ["scout.md"] for t in board)


async def test_missing_files_are_sent_back_once_then_asked(tmp_path):
    svc = _svc(tmp_path, team=TEAM.replace("{extra}", "STUB_SKIP_OUTPUTS"))
    run = teams.launch(svc, "mini", {"topic": "plumbers", "extra": ""})
    for _ in range(12):
        await worker_main(svc, once=True, poll=0.01, worker_id="t")
        if scheduler.get_run(svc, run["id"])["status"] in ("done", "failed", "blocked"):
            break
    r = scheduler.get_run(svc, run["id"])
    assert r["status"] == "blocked"                         # never "passed" without its files: you decide
    seat = json.loads(_tasks(svc, run["id"])[0]["input"])
    assert seat["output_retry"] is True                     # it was sent back once
    msgs = [e["message"] for e in svc.events.since(run["id"])]
    assert any("sent back once" in m for m in msgs) and any("Still missing after a retry" in m for m in msgs)
    box = scheduler.inbox(svc)
    held = [i for i in box if i["kind"] == "accept_report" and i["run_id"] == run["id"]]
    assert held and "Deliverables never written" in held[0]["text"]


def test_write_output_stays_inside_the_run(tmp_path):
    import asyncio

    from kbos.tools.actions import write_output
    svc = _svc(tmp_path)

    class Ctx:
        run = {"id": "run_x"}
    r = asyncio.run(write_output(svc, {"path": "posts/a.md", "content": "hi"}, Ctx()))
    assert r["content"] == "saved posts/a.md"
    for bad in ("../escape.md", "../../x.md", "/../../y.md"):
        with pytest.raises(ValueError):
            asyncio.run(write_output(svc, {"path": bad, "content": "no"}, Ctx()))
    with pytest.raises(ValueError, match="1 MB"):
        asyncio.run(write_output(svc, {"path": "big.txt", "content": "x" * 1_000_001}, Ctx()))


def test_new_team_copies_into_your_folder(tmp_path):
    svc = _svc(tmp_path)
    p = teams.new_team(svc.settings, "my-seo", "seo-team")
    assert p.parent == svc.settings.teams_dir and "key: my-seo" in p.read_text(encoding="utf-8")
    assert teams.get(svc.settings, "my-seo")["source"] == "yours"
    with pytest.raises(teams.TeamError, match="already exists"):
        teams.new_team(svc.settings, "my-seo")


async def test_api_teams_files_inbox_and_whats_new(tmp_path, monkeypatch):
    import io
    import zipfile

    from fastapi.testclient import TestClient

    from kbos.api.app import create_app
    monkeypatch.delenv("KBOS_API_TOKEN", raising=False)
    svc = _svc(tmp_path)
    c = TestClient(create_app(svc))
    keys = {t["key"]: t for t in c.get("/api/teams").json()}
    assert keys["mini"]["vars"]["url"]["required"] is False and keys["mini"]["seats"][0]["outputs"] == ["scout.md"]
    assert c.post("/api/teams/mini/run", json={"vars": {}}).status_code == 400          # topic is required
    run = c.post("/api/teams/mini/run", json={"vars": {"topic": "plumbers"}}).json()
    for _ in range(8):
        await worker_main(svc, once=True, poll=0.01, worker_id="t")
        if scheduler.get_run(svc, run["id"])["status"] == "done":
            break
    files = c.get(f"/api/runs/{run['id']}/files").json()
    assert [f["path"] for f in files] == ["scout.md", "drafts/01.md"]
    assert "Draft from the stub" in c.get(f"/api/runs/{run['id']}/files/drafts/01.md").text
    assert c.get(f"/api/runs/{run['id']}/files/../../k.sqlite").status_code == 404
    z = zipfile.ZipFile(io.BytesIO(c.get(f"/api/runs/{run['id']}/files.zip").content))
    assert sorted(z.namelist()) == ["drafts/01.md", "scout.md"]
    assert c.put("/api/teams/mini/schedule", json={"when": "mon 08:00", "vars": {"topic": "x"}}).json()["when"] == "mon 08:00"
    assert c.put("/api/teams/mini/schedule", json={"when": "someday"}).status_code == 400
    assert isinstance(c.get("/api/inbox").json(), list)
    v = c.get("/api/version").json()
    assert v["version"] and v["check"] is False and v["update_available"] is False      # no check unless you turn it on
    news = c.get("/api/changelog").json()
    assert len(news["unseen"]) == 1 and news["unseen"][0]["version"] == v["version"]
    c.post("/api/changelog/seen")
    assert c.get("/api/changelog").json()["unseen"] == []


def test_a_reclaimed_task_stops_its_stale_copy(tmp_path):
    svc = _svc(tmp_path)
    run = teams.launch(svc, "mini", {"topic": "plumbers"})
    t = scheduler.claim_next(svc, "w1")
    assert scheduler.heartbeat(svc, t["id"], "w1", t["attempt"])
    svc.db.conn.execute("UPDATE tasks SET lease_expires_at='2000-01-01T00:00:00+00:00' WHERE id=?", (t["id"],))
    again = scheduler.claim_next(svc, "w1")                 # same worker reclaims it: attempt moves on
    assert again["id"] == t["id"] and again["attempt"] == t["attempt"] + 1
    assert not scheduler.heartbeat(svc, t["id"], "w1", t["attempt"])          # the old copy is told to stop
    assert scheduler.heartbeat(svc, t["id"], "w1", again["attempt"])          # the new one carries on
    assert run["id"] == t["run_id"]


def test_last_steps_ask_for_owed_files(tmp_path):
    from kbos.runtime.turn_loop import _still_owed
    svc = _svc(tmp_path)
    run = teams.launch(svc, "mini", {"topic": "plumbers"})

    class Ctx:
        pass
    ctx = Ctx()
    ctx.svc, ctx.run, ctx.task, ctx.ephemeral = svc, run, {"input": {"outputs": ["scout.md", "drafts/*.md"]}}, False
    assert _still_owed(ctx) == ["scout.md", "drafts/*.md"]
    d = tmp_path / "data" / "runs" / run["id"] / "files"
    d.mkdir(parents=True)
    (d / "scout.md").write_text("x", encoding="utf-8")
    assert _still_owed(ctx) == ["drafts/*.md"]
    ctx.task = {"input": {}}
    assert _still_owed(ctx) == []                           # not a team seat: the usual last-step rule


async def test_no_retry_when_the_budget_is_spent(tmp_path):
    svc = _svc(tmp_path, team=TEAM.replace("{extra}", "STUB_SKIP_OUTPUTS"))
    run = teams.launch(svc, "mini", {"topic": "plumbers", "extra": ""}, budget=50000)
    svc.db.conn.execute("UPDATE runs SET tokens_used=49000 WHERE id=?", (run["id"],))
    for _ in range(8):
        await worker_main(svc, once=True, poll=0.01, worker_id="t")
        if scheduler.get_run(svc, run["id"])["status"] in ("done", "failed", "blocked"):
            break
    msgs = [e["message"] for e in svc.events.since(run["id"])]
    assert not any("sent back once" in m for m in msgs)
    assert any("no budget left to retry" in m for m in msgs)
