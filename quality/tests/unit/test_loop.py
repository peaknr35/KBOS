"""M27: the KBOS Loop — a builder drafts, a different judge grades /100, repeat until it passes, out of rounds or stalls."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from kbos.runtime import loop, scheduler
from kbos.runtime.worker import worker_main
from kbos.services import Services
from tests.conftest import make_settings

TASK = "Write a five-line cold email for agency owners"
BAR = "Five lines, one call to action, reads like a human wrote it."


def _svc(tmp_path, **over):
    s = make_settings(tmp_path, models={"default": "stub", "cheap": "stub/stub-cheap"}, **over)
    return Services(s, db_path=tmp_path / "k.sqlite")


async def _drain(svc, run_id, n=6):
    for _ in range(n):
        await worker_main(svc, once=True, poll=0.01, worker_id="t")
        if scheduler.get_run(svc, run_id)["status"] in ("done", "failed"):
            return


async def test_loop_passes_after_rounds_and_keeps_everything(tmp_path):
    svc = _svc(tmp_path)
    run = loop.create_loop(svc, TASK, BAR)
    await _drain(svc, run["id"])
    d = loop.detail(svc, run["id"])
    assert scheduler.get_run(svc, run["id"])["status"] == "done"
    assert d["result"]["scores"] == [54, 69, 84, 99] and d["result"]["passed"] and d["result"]["stop"] == "passed"
    assert [r["pass"] for r in d["rounds"]] == [False, False, False, True]
    assert d["params"]["builder"] == "stub/stub-cheap" and d["params"]["judge"] == "stub/stub-1"
    files = tmp_path / "data" / "runs" / run["id"] / "files"
    assert sorted(f.name for f in files.iterdir()) == ["final.md", "round-1.md", "round-2.md", "round-3.md",
                                                       "round-4.md", "rounds.json"]
    assert json.loads((files / "rounds.json").read_text())["best_round"] == 4
    assert "54 → 69 → 84 → 99" in d["markdown"] and "Opening line is too generic" in d["markdown"]
    vault = list(Path(svc.settings.wiki_dir).glob("loops/*.md"))
    assert len(vault) == 1 and "99/100" in vault[0].read_text(encoding="utf-8")


async def test_loop_stops_at_max_rounds_and_keeps_the_best(tmp_path):
    svc = _svc(tmp_path)
    run = loop.create_loop(svc, TASK, BAR, max_rounds=2)
    await _drain(svc, run["id"])
    r = loop.detail(svc, run["id"])["result"]
    assert r["scores"] == [54, 69] and not r["passed"] and r["stop"] == "rounds" and r["best_round"] == 2


async def test_loop_stops_when_it_stalls(tmp_path):
    svc = _svc(tmp_path)
    run = loop.create_loop(svc, TASK + " STUB_STALL", BAR, max_rounds=6)
    await _drain(svc, run["id"])
    r = loop.detail(svc, run["id"])["result"]
    assert r["scores"] == [60, 60, 60] and r["stop"] == "stalled"


def test_the_judge_is_never_the_builder(tmp_path):
    svc = _svc(tmp_path)
    with pytest.raises(loop.LoopError, match="different model"):
        loop.create_loop(svc, TASK, BAR, builder="stub/stub-1", judge="default")      # default = stub/stub-1
    with pytest.raises(loop.LoopError, match="what \"done\" means"):
        loop.create_loop(svc, TASK, "short")
    s = make_settings(tmp_path / "b")                                                 # no [models] cheap
    with pytest.raises(loop.LoopError, match="cheap"):
        loop.resolve(s, "cheap")


def test_the_judge_reply_is_checked():
    v, why = loop.validate_verdict({"score": "88", "issues": ["too long", {"what": "no CTA", "fix": "add one"}]})
    assert v["score"] == 88 and [i["what"] for i in v["issues"]] == ["too long", "no CTA"]
    assert loop.validate_verdict({"score": 140})[0] is None
    assert loop.validate_verdict("nope")[0] is None


async def test_loop_api(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from kbos.api.app import create_app
    monkeypatch.delenv("KBOS_API_TOKEN", raising=False)
    svc = _svc(tmp_path)
    c = TestClient(create_app(svc))
    assert c.post("/api/loops", json={"task": TASK, "done": BAR, "builder": "default", "judge": "default"}).status_code == 400
    run = c.post("/api/loops", json={"task": TASK, "done": BAR}).json()
    await _drain(svc, run["id"])
    d = c.get(f"/api/loops/{run['id']}").json()
    assert d["result"]["passed"] and len(d["rounds"]) == 4
    assert c.get("/api/loops").json()[0]["id"] == run["id"]
    m = c.get("/api/loop/models").json()
    assert {x["value"] for x in m["models"]} >= {"default", "cheap"}
