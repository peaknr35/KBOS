"""The board is wired into the rest of KBOS: cards see notes, memories, wiki, decisions, cards and runs; a dispatched
card carries that context and any KBOS deliverable or rubric; finished cards teach the brain; sleep and decisions put
cards on the board; the brain view counts cards; teammates never see the owner's context."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from kbos.api.app import create_app
from kbos.board import AGENT_READY, BoardError
from kbos.runtime.worker import worker_main
from kbos.services import Services
from tests.conftest import make_settings

BRIEF = "What do my notes say about launch timing?\n- When should we launch?\nConstraints:\n- notes only"
DONE = "a launch month is named with a cited note"


async def drain(svc):
    await worker_main(svc, once=True, poll=0.01, worker_id="test-worker")


def brain(svc):
    svc.knowledge.ingest_text("Launch plan", "# Launch plan\n\nRunway check: six months of runway, so we launch in November.")
    svc.memory.remember("I prefer launching products in November, before the holidays", kind="preference")
    svc.decisions.record("Launch timing", "launch in November", question="When do we launch?", assumptions=["six months of runway"])


def test_a_card_sees_every_angle(services):
    brain(services)
    done_run(services, "Launch research")
    b = services.board
    b.add("Launch email copy")
    card = b.add("Launch timing", brief=BRIEF, done_when=DONE)
    ctx = b.context(card["id"])
    assert ctx["notes"] and ctx["notes"][0]["title"] == "Launch plan"
    assert any("November" in m["content"] for m in ctx["memories"])
    assert ctx["decisions"][0]["title"] == "Launch timing"
    assert [c["title"] for c in ctx["cards"]] == ["Launch email copy"]
    assert ctx["runs"] and ctx["runs"][0]["goal"] == "Launch research"


def done_run(svc, goal):
    svc.db.conn.execute("INSERT INTO runs (id, kind, goal, spec, status, stage, persona, provider, model, budget_tokens, created_at, updated_at) "
                        "VALUES ('run_old','research',?,'','done','final_report','researcher','','',1000,'2026-01-01','2026-01-01')", (goal,))
    return "run_old"


def test_the_spec_points_at_context_but_never_pastes_memories(services):
    brain(services)
    card = services.board.add("Launch timing", brief=BRIEF, done_when=DONE, deliverable="decision", rubrics=["principles"])
    spec = services.board.spec_for(services.board.get(card["id"]))
    assert "**Deliverable:** decision" in spec and "**Rubrics:** principles" in spec
    assert "## Context from your brain" in spec and "Decision dec_" in spec and "Related note: Launch plan" in spec
    assert "before the holidays" not in spec                     # memory text stays in <memory>, recalled by the worker
    with pytest.raises(BoardError, match="no rubric"):
        services.board.add("x", rubrics=["nope"])


async def test_a_decision_card_drafts_a_linked_decision_and_teaches_the_brain(services):
    brain(services)
    b = services.board
    card = b.add("Launch timing", brief=BRIEF, done_when=DONE, deliverable="decision", labels=[AGENT_READY], status="next")
    await drain(services)
    card = b.get(card["id"])
    assert card["status"] == "done"
    assert card["decision_id"] and services.decisions.get(card["decision_id"])["status"] == "open"
    assert any(f"kbos decide confirm {card['decision_id']}" in c["body"] for c in card["comments"])
    mem = services.memory.get(card["memory_id"])
    assert mem and "Board card done: Launch timing" in mem["content"]


def test_a_person_finishing_a_card_also_teaches_the_brain(services):
    b = services.board
    c = b.add("Book the venue for the workshop", brief="Cedar room, 12 people")
    c = b.move(c["id"], "done")
    assert "Book the venue" in services.memory.get(c["memory_id"])["content"]


async def test_sleep_puts_due_decisions_and_stuck_cards_on_the_board(services):
    from kbos.memory.loop.consolidate import consolidate
    d = services.decisions.record("Stop the nightly sync during the day", "stop it", review="0d")
    stuck = services.board.add("Waiting on the vendor")
    services.board.move(stuck["id"], "waiting")
    services.db.conn.execute("UPDATE board_tasks SET updated_at='2026-01-01T00:00:00+00:00' WHERE id=?", (stuck["id"],))
    await consolidate(services, use_llm=False)
    review = [c for c in services.board.list(status="inbox") if c["origin"] == f"decision:{d['id']}"]
    assert len(review) == 1 and review[0]["decision_id"] == d["id"]
    await consolidate(services, use_llm=False)
    assert len([c for c in services.board.list() if c["origin"] == f"decision:{d['id']}"]) == 1      # once per decision
    titles = [r[0] for r in services.db.conn.execute("SELECT title FROM insights WHERE kind='stale'")]
    assert any("Card stuck in Waiting" in t for t in titles)


def test_an_insight_becomes_a_card_once(services):
    from kbos.memory.loop.consolidate import insight
    insight(services.db.conn, "theme", "Recurring theme: launch", "launch came up 4 times", [], "launch-w1")
    iid = services.db.conn.execute("SELECT id FROM insights").fetchone()[0]
    a = services.board.from_insight(iid)
    b = services.board.from_insight(iid)
    assert a["id"] == b["id"] and a["title"] == "Recurring theme: launch"
    assert services.db.conn.execute("SELECT status FROM insights WHERE id=?", (iid,)).fetchone()[0] == "seen"


def test_the_brain_view_counts_and_opens_cards(tmp_path, monkeypatch):
    monkeypatch.delenv("KBOS_API_TOKEN", raising=False)
    svc = Services(make_settings(tmp_path), db_path=tmp_path / "k.sqlite")
    c = TestClient(create_app(svc))
    card = svc.board.add("Plan the offsite", brief="two days, 12 people")
    svc.board.comment(card["id"], "venue shortlist attached")
    from kbos.api.routes_brain import brain_stats
    assert brain_stats(svc)["cards"] == 1
    item = c.get("/api/brain/item", params={"region": "prefrontal", "n": 0, "of": 1}).json()
    assert item["kind"] == "card" and item["title"] == "Plan the offsite" and "venue shortlist" in item["body"]
    types = [e["type"] for e in svc.events.recent(20)]
    assert "board" in types


def test_teammates_see_only_their_cards_and_never_the_owners_context(tmp_path, monkeypatch):
    monkeypatch.setenv("KBOS_API_TOKEN", "owner-secret")
    svc = Services(make_settings(tmp_path), db_path=tmp_path / "k.sqlite")
    c = TestClient(create_app(svc))
    owner = {"Authorization": "Bearer owner-secret"}
    c.post("/api/board/people", json={"name": "Dev", "contact": "dev@example.com"}, headers=owner)
    dev = {"Authorization": "Bearer " + c.post("/api/board/people/Dev/token", headers=owner).json()["token"]}
    private = c.post("/api/board/cards", json={"title": "Owner research"}, headers=owner).json()
    theirs = c.post("/api/board/cards", json={"title": "Captions", "assignee": "Dev"}, headers=owner).json()
    titles = [x["title"] for x in c.get("/api/board", headers=dev).json()["cards"]]
    assert titles == ["Captions"]
    assert c.get(f"/api/board/cards/{private['id']}", headers=dev).status_code == 404
    assert c.post(f"/api/board/cards/{private['id']}/comments", json={"body": "hi"}, headers=dev).status_code == 403
    assert c.get(f"/api/board/cards/{theirs['id']}/context", headers=dev).status_code == 403
    assert c.get(f"/api/board/cards/{theirs['id']}/context", headers=owner).status_code == 200
    assert all("contact" not in p for p in c.get("/api/board/people", headers=dev).json())
