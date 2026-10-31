"""The Station view (M28): rooms = a team's seats, hallways = `after`, placed tools = seat grants. Grants only ever
narrow what a seat's role may use; hallways can't loop; saving writes your copy in data/teams/, never factory/."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from kbos.paths import TEAMS_DIR
from kbos.runtime import teams


def _seat(svc, key, label):
    return next(s for s in teams.get(svc.settings, key)["seats"] if s["label"] == label)


def test_station_reads_rooms_hallways_and_the_shelf(services):
    st = teams.station(services, "seo-team")
    rooms = {r["label"]: r for r in st["rooms"]}
    assert rooms["plan"]["after"] == ["keywords", "posts"] and st["source"] == "kbos"
    assert "kb_search" in st["shelf"]["researcher"] and st["run"] is None


def test_save_writes_your_copy_never_factory(services):
    shipped = (TEAMS_DIR / "seo-team.yaml").read_text(encoding="utf-8")
    st = teams.save_station(services, "seo-team", [
        {"label": "keywords", "tools": ["kb_search", "web_search"], "x": 40, "y": 60},
        {"label": "links", "after": ["posts"]}])
    assert (TEAMS_DIR / "seo-team.yaml").read_text(encoding="utf-8") == shipped
    mine = services.settings.teams_dir / "seo-team.yaml"
    data = yaml.safe_load(mine.read_text(encoding="utf-8"))
    assert data["station"]["rooms"]["keywords"] == {"x": 40, "y": 60}
    assert st["source"] == "yours" and _seat(services, "seo-team", "keywords")["tools"] == ["kb_search", "web_search"]
    labels = [s["label"] for s in data["seats"]]
    assert labels.index("posts") < labels.index("links")                    # saved in hallway order


@pytest.mark.parametrize("rooms, why", [
    ([{"label": "keywords", "after": ["plan"]}], "circle"),
    ([{"label": "keywords", "after": ["keywords"]}], "another room"),
    ([{"label": "nobody", "tools": []}], "no seat"),
    ([{"label": "keywords", "tools": ["write_code"]}], "can't use"),
])
def test_bad_layouts_are_refused_and_nothing_is_written(services, rooms, why):
    with pytest.raises(teams.TeamError, match=why):
        teams.save_station(services, "seo-team", rooms)
    assert not (services.settings.teams_dir / "seo-team.yaml").exists()


def test_grants_stay_within_the_role(services):
    allowed = ["kb_search", "web_search", "connectors"]
    s = services.settings
    assert teams.grant_ok(s, allowed, "kb_search")
    assert not teams.grant_ok(s, allowed, "shell_run")
    assert not teams.grant_ok(s, allowed, "crm_*")                    # no such connector
    from kbos import connectors as C
    from kbos.config import ConnectorCfg
    C.add(s, ConnectorCfg(name="crm", command="crm-mcp"))
    assert teams.grant_ok(s, allowed, "crm_*") and teams.grant_ok(s, allowed, "crm_open_deals")
    assert not teams.grant_ok(s, ["kb_search"], "crm_open_deals")      # the role has no connectors at all


async def test_a_seat_grant_narrows_the_worker_at_run_time(services, monkeypatch):
    import json
    from kbos.runtime import scheduler
    from kbos import connectors as C
    from kbos.config import ConnectorCfg
    from kbos.runtime.worker import worker_main
    C.add(services.settings, ConnectorCfg(name="crm", command="crm-mcp"))
    teams.save_station(services, "seo-team", [{"label": "keywords", "tools": ["kb_search", "crm_*"]}])
    run = teams.launch(services, "seo-team", {"topic": "AI agents for plumbers"})
    inputs = [json.loads(r[0]) for r in services.db.conn.execute("SELECT input FROM tasks WHERE run_id=?", (run["id"],))]
    assert next(i for i in inputs if i.get("label") == "keywords")["tools"] == ["kb_search", "crm_*"]
    seen: dict[str, list[str]] = {}
    real = scheduler.ROLE_FN["researcher"]

    async def spy(ctx):
        seen[ctx.task["input"].get("label", "")] = list(ctx.persona.allowed_tools)
        return await real(ctx)
    monkeypatch.setitem(scheduler.ROLE_FN, "researcher", spy)
    for _ in range(4):
        await worker_main(services, once=True, poll=0.01)
    assert seen["keywords"] == ["kb_search", "crm_*", "write_output"]        # write_output comes with the seat's file
    assert "web_search" in seen["links"]                                     # an ungranted seat keeps its role's tools
    assert Path(services.settings.teams_dir / "seo-team.yaml").exists()
