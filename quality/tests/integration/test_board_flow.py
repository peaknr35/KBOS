"""The shared board end to end: a card becomes a run and comes back Done; a comment revises it; agents hand off to
each other; external AIs claim cards; a teammate's board token opens the board and nothing else."""

from __future__ import annotations

from fastapi.testclient import TestClient

from kbos.api.app import create_app
from kbos.board import AGENT_READY
from kbos.runtime.worker import worker_main
from kbos.services import Services
from tests.conftest import make_settings

READY = dict(brief="Summarize what my notes say.\n- What is the main obstacle in quantum computing?\nConstraints:\n- notes only",
             done_when="the main obstacle is named with a cited note")


async def drain(svc):
    await worker_main(svc, once=True, poll=0.01, worker_id="test-worker")


def seed(svc):
    svc.knowledge.ingest_text("Quantum notes", "# Quantum\n\nQubits use superposition. Error correction is the main obstacle in 2026.")


async def test_card_to_run_to_done_then_comment_revises(services):
    seed(services)
    b = services.board
    card = b.add("Quantum obstacle", labels=[AGENT_READY], status="next", **READY)
    assert card["status"] == "doing"
    await drain(services)
    card = b.get(card["id"])
    assert card["status"] == "done" and card["comments"][-1]["kind"] == "result"
    assert "Done:" in card["comments"][-1]["body"]
    b.comment(card["id"], "Say it in one sentence.")
    assert b.get(card["id"])["status"] == "doing"                  # the run reopened; the card follows
    await drain(services)
    card = b.get(card["id"])
    assert card["status"] == "done"
    assert sum(c["kind"] == "result" for c in card["comments"]) == 2
    assert len(services.artifacts.for_run(card["run_id"], "report")) >= 2


async def test_an_agents_handoff_lands_in_inbox(services):
    from kbos.runtime.ctx import TaskCtx
    from kbos.runtime.personas import get_persona
    ctx = TaskCtx(svc=services, run={"id": "run_x", "goal": "g", "budget_tokens": 1000}, task={"id": None, "role": "researcher", "input": {}},
                  persona=get_persona("researcher", "researcher"), ephemeral=True)
    out = await services.tools.tools["board_add"].fn(services, {"title": "Write the benchmark script", "assignee": "coder",
                                                            "brief": "time FTS5 vs LIKE"}, ctx)
    card = services.board.list(status="inbox")[0]
    assert "Inbox" in out["summary"] and card["assignee"] == "coder" and AGENT_READY in card["labels"]
    assert card["run_id"] is None                                   # you start it; agents don't fan out on their own


async def test_with_agents_may_dispatch_an_agent_handoff_starts(services):
    services.settings.board.agents_may_dispatch = True
    from kbos.runtime.ctx import TaskCtx
    from kbos.runtime.personas import get_persona
    ctx = TaskCtx(svc=services, run={"id": "run_x", "goal": "g", "budget_tokens": 1000}, task={"id": None, "role": "researcher", "input": {}},
                  persona=get_persona("researcher", "researcher"), ephemeral=True)
    await services.tools.tools["board_add"].fn(services, {"title": "Benchmark", "assignee": "analyst", **READY}, ctx)
    card = services.board.list()[0]
    assert card["status"] == "doing" and card["run_id"].startswith("run_")


async def test_mcp_board_tools(services):
    from mcp import Client
    from kbos.mcp import build_server

    def text(r):
        return "\n".join(c.text for c in r.content if getattr(c, "text", None))
    async with Client(build_server(services)) as c:
        out = text(await c.call_tool("board_add", {"title": "Refactor the CLI", "assignee": "claude-code", "agent_ready": True,
                                                    "status": "next", **READY}))
        assert "Next" in out
        assert "Refactor the CLI" in text(await c.call_tool("board_claim", {"agent": "claude-code"}))
        card = services.board.list(status="doing")[0]
        await c.call_tool("board_comment", {"card_id": card["id"], "body": "done: see PR", "author": "claude-code"})
        await c.call_tool("board_move", {"card_id": card["id"], "status": "done", "author": "claude-code"})
        assert services.board.get(card["id"])["status"] == "done"
        assert "Refactor the CLI" in text(await c.call_tool("board", {}))


def test_a_board_token_opens_the_board_and_nothing_else(tmp_path, monkeypatch):
    monkeypatch.setenv("KBOS_API_TOKEN", "owner-secret")
    svc = Services(make_settings(tmp_path), db_path=tmp_path / "k.sqlite")
    c = TestClient(create_app(svc))
    owner = {"Authorization": "Bearer owner-secret"}
    assert c.post("/api/board/people", json={"name": "Dev"}, headers=owner).status_code == 200
    token = c.post("/api/board/people/Dev/token", headers=owner).json()["token"]
    dev = {"Authorization": f"Bearer {token}"}
    assert c.get("/api/board/me", headers=dev).json()["name"] == "Dev"
    assert c.get(f"/api/board/me?token={token}").status_code == 401             # never from the URL
    assert c.get("/api/board/me?token=owner-secret").status_code == 401
    mine = c.post("/api/board/cards", json={"title": "Check captions"}, headers=dev).json()
    theirs = c.post("/api/board/cards", json={"title": "Owner only"}, headers=owner).json()
    assert c.post(f"/api/board/cards/{mine['id']}/comments", json={"body": "on it"}, headers=dev).status_code == 200
    assert c.post(f"/api/board/cards/{theirs['id']}/move", json={"status": "doing"}, headers=dev).status_code == 403
    assert c.post("/api/board/people", json={"name": "Eve"}, headers=dev).status_code == 403
    assert c.get("/api/memory", headers=dev).status_code == 401           # the rest of KBOS stays yours
    assert c.get("/api/runs", headers=dev).status_code == 401
    c.delete("/api/board/people/Dev/token", headers=owner)
    assert c.get("/api/board/me", headers=dev).status_code == 401


async def test_whatsapp_task_and_agent_capture(services, monkeypatch):
    from kbos.integrations import whatsapp
    sent = []

    async def fake_send(svc, to, text):
        sent.append(text)
    monkeypatch.setattr(whatsapp, "send_text", fake_send)
    services.settings.integrations.whatsapp_allowed_numbers = ["351"]
    await whatsapp.handle_message(services, {"id": "w1", "from": "351", "text": "/task Book the venue\nfor 12 people"})
    card = services.board.list(status="inbox")[0]
    assert card["title"] == "Book the venue" and card["brief"] == "for 12 people" and "Inbox" in sent[-1]
    await whatsapp.handle_message(services, {"id": "w2", "from": "351", "text": (
        "/agent Quantum obstacle\nWhat do my notes say?\n- What is the main obstacle?\nConstraints:\n- notes only\n"
        "done when: the obstacle is named with a cited note")})
    assert "agent is on it" in sent[-1]
    await whatsapp.handle_message(services, {"id": "w3", "from": "351", "text": "/agent Improve everything"})
    assert "agent is on it" in sent[-1]                   # a title is enough: the rest is drafted
    services.settings.board.auto_draft = False
    await whatsapp.handle_message(services, {"id": "w3b", "from": "351", "text": "/agent Improve everything"})
    assert "isn't ready" in sent[-1]
    await whatsapp.handle_message(services, {"id": "w4", "from": "351", "text": "/board"})
    assert "Improve everything" in sent[-1]
