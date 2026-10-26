"""M12 crew + action tools: per-call approvals, workspace sandboxing, plugins, crew DAG, per-role model, lessons, handoff."""

from __future__ import annotations

import json
import socket

import httpx
import pytest

from kbos.runtime.schemas import parse_spec, render_spec
from kbos.services import Services
from kbos.tools import actions
from tests.conftest import Recorder, make_settings


class Ctx:
    def __init__(self, run_id="run_t"):
        self.run = {"id": run_id}


def test_http_get_free_post_needs_approval_and_private_hosts_refused(services, monkeypatch):
    reg = services.tools
    assert not reg.needs_approval("http_request", {"method": "GET", "url": "https://api.example.com"})
    assert reg.needs_approval("http_request", {"method": "POST", "url": "https://api.example.com"})
    with pytest.raises(ValueError, match="private"):
        actions._public_host("http://127.0.0.1:8787/api/config")
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [(None, None, None, None, ("93.184.216.34", 0))])
    rec = Recorder(lambda r: httpx.Response(200, json={"ok": True}))
    svc = Services(make_settings(services.settings.data_dir.parent), db_path=services.settings.data_dir.parent / "x.sqlite", transport=rec.transport)
    import asyncio
    out = asyncio.run(actions.http_request(svc, {"method": "GET", "url": "https://api.example.com/v1/x"}, Ctx()))
    assert "HTTP 200" in out["content"] and rec.requests[0].url.host == "api.example.com"


async def test_sheets_and_sqlite_stay_in_the_run_workspace(services):
    ctx = Ctx()
    await actions.sheet_write(services, {"path": "prices.xlsx", "rows": [["item", "price"], ["oak", 120], ["pine", 80]]}, ctx)
    got = await actions.sheet_read(services, {"path": "prices.xlsx"}, ctx)
    assert "oak,120" in got["content"]
    await actions.sheet_write(services, {"path": "a.csv", "rows": [["x"], ["1"]]}, ctx)
    assert "1" in (await actions.sheet_read(services, {"path": "a.csv"}, ctx))["content"]
    with pytest.raises(ValueError, match="outside"):
        await actions.sheet_read(services, {"path": "../../kbos.sqlite"}, ctx)
    assert services.tools.needs_approval("sqlite_query", {"sql": "CREATE TABLE t (a)"})
    assert not services.tools.needs_approval("sqlite_query", {"sql": "SELECT 1"})
    await actions.sqlite_query(services, {"sql": "CREATE TABLE t (a)"}, ctx)
    await actions.sqlite_query(services, {"sql": "INSERT INTO t VALUES (7)"}, ctx)
    r = await actions.sqlite_query(services, {"sql": "SELECT a FROM t"}, ctx)
    assert json.loads(r["content"])["rows"] == [[7]]


def test_plugins_enable_by_env_and_side_effects_need_approval(tmp_path, monkeypatch):
    from kbos.tools import plugins
    folder = tmp_path / "plugins" / "weather"
    folder.mkdir(parents=True)
    (folder / "manifest.json").write_text(json.dumps({"name": "weather", "env": ["WEATHER_KEY"], "tools": [
        {"name": "now", "description": "current weather", "args": {"city": "name"}},
        {"name": "alert", "description": "post an alert", "side_effect": True}]}), encoding="utf-8")
    (folder / "plugin.py").write_text("async def now(args, env, http):\n    return f\"sunny in {args['city']} ({len(env['WEATHER_KEY'])})\"\n"
                                      "async def alert(args, env, http):\n    return 'posted'\n", encoding="utf-8")
    monkeypatch.setattr(plugins, "PLUGIN_DIR", tmp_path / "plugins")
    assert plugins.listing()[0]["enabled"] is False and plugins.listing()[0]["missing_env"] == ["WEATHER_KEY"]
    monkeypatch.setenv("WEATHER_KEY", "abc")
    svc = Services(make_settings(tmp_path), db_path=tmp_path / "k.sqlite")
    reg = svc.tools
    reg.refresh_plugins()
    assert {"weather_now", "weather_alert"} <= set(reg.tools)
    assert reg.check("weather_now", ["plugins"])[0] and not reg.check("weather_now", ["kb_search"])[0]
    assert reg.needs_approval("weather_alert", {}) and not reg.needs_approval("weather_now", {})
    import asyncio
    assert "sunny in Springfield (3)" in asyncio.run(reg.tools["weather_now"].fn(svc, {"city": "Springfield"}, None))["content"]


def test_shipped_plugins_load_and_stay_off_without_keys():
    from kbos.tools.plugins import listing
    names = {p["name"]: p for p in listing()}
    assert {"github", "hubspot", "shopify", "gmail"} <= set(names)
    assert all(not names[n]["enabled"] and names[n]["missing_env"] for n in ("github", "hubspot", "shopify", "gmail"))
    assert [t["side_effect"] for t in names["gmail"]["tools"] if t["name"] == "gmail_draft"] == [True]


def test_crew_round_trips_through_the_spec_markdown():
    spec = {"title": "Pricing study", "objective": "pick a price", "questions": ["What do competitors charge?"],
            "crew": [{"label": "competitors", "role": "researcher", "brief": "Collect 5 competitor prices"},
                     {"label": "Model It", "role": "coder", "brief": "Compute margins", "after": ["competitors"]},
                     {"label": "compare", "role": "writer", "brief": "Weigh options", "after": ["model-it", "nope"]}]}
    md = render_spec(parse_spec(render_spec(__import__("kbos.runtime.schemas", fromlist=["coerce"]).coerce("director", spec))))
    back = parse_spec(md)
    assert [(w["label"], w["role"], w["after"]) for w in back["crew"]] == [
        ("competitors", "researcher", []), ("model-it", "coder", ["competitors"]), ("compare", "analyst", ["model-it"])]


async def test_crew_dag_runs_with_per_role_model_and_leaves_a_lesson(tmp_path, monkeypatch):
    from kbos.runtime.scheduler import claim_next, create_run, execute_task, plan_tasks, run_detail as get_run
    s = make_settings(tmp_path, runtime={"require_spec_approval": False, "lease_seconds": 2})
    s.roles = {"coder": __import__("kbos.config", fromlist=["RoleCfg"]).RoleCfg(provider="stub", model="stub-cheap")}
    svc = Services(s, db_path=tmp_path / "k.sqlite")
    svc.knowledge.ingest_text("Prices", "# Prices\n\nCompetitor A charges 49 dollars a month for the pricing plan.")
    run = create_run(svc, "Pricing study")
    run_id = run["id"] if isinstance(run, dict) else run
    md = render_spec({"title": "Pricing study", "objective": "pick a price", "questions": ["What do competitors charge?"],
                      "crew": [{"label": "competitors", "role": "researcher", "brief": "What do competitors charge for the pricing plan?", "after": []},
                               {"label": "margins", "role": "coder", "brief": "Compute margins on the pricing plan", "after": ["competitors"]}]})
    svc.db.conn.execute("DELETE FROM tasks WHERE run_id=?", (run_id,))
    plan_tasks(svc, run_id, md)
    tasks = get_run(svc, run_id)["tasks"]
    assert [t["role"] for t in tasks] == ["researcher", "coder", "writer", "verifier"]
    seen_models = []
    orig = svc.provider

    def spy(name=None, key=None):
        p = orig(name, key)
        real = p.complete

        async def complete(req):
            seen_models.append(req.model)
            return await real(req)
        p.complete = complete
        return p
    svc.provider = spy
    for _ in range(8):
        t = claim_next(svc, "w1")
        if not t:
            break
        await execute_task(svc, t, "w1")
    run = get_run(svc, run_id)
    assert run["status"] == "done", run.get("error")
    assert "stub-cheap" in seen_models                      # the coder used its [roles.coder] model
    coder = next(t for t in run["tasks"] if t["role"] == "coder")
    assert coder["status"] == "done"
    lessons = [m for m in svc.memory.list() if m["content"].startswith("Lesson from the research run")]
    assert lessons and lessons[0]["trust"] == "medium" and "1 researcher, 1 coder" in lessons[0]["content"]


def test_handoff_starts_tomorrows_brief(services):
    d = services.memory.remember("Left off at the Acme checkout bug — start with the Stripe webhook logs", kind="handoff",
                                 source=("handoff", "cli"))
    assert d.action == "accept"
    b = services.memory.today()
    assert b["handoff"]["note"].startswith("Left off") and b["suggested_focus"].startswith("Pick up where you left off")
