"""A correction of an answer is the owner's word only when the owner gave it. An AI tool over MCP, or a script on the
REST API holding the token, can say an answer was wrong, but its "right answer" waits for your yes like any other AI
write. Before this fix, MCP `feedback(correction=…)` was stored as a high-trust correction and replaced your fact."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from mcp import Client
from mcp.types import Implementation

from kbos.api.app import create_app
from kbos.mcp import build_server
from kbos.memory.episodic.feedback import give

TOKEN = "owner-token-for-tests"
OWNER = {"Authorization": f"Bearer {TOKEN}"}


def _answer(services, question: str) -> str:
    from kbos.knowledge.answer import _archive
    trace = {"question": question, "memory_ids": [], "matched_ids": [], "evidence_ids": [], "cited_ids": [],
             "evidence_titles": {}}
    _, _, aid = _archive(services, None, question, "an answer", [],
                         {"provider": "stub", "model": "stub-1", "tokens_in": 1, "tokens_out": 1}, "web", trace)
    return aid


def _text(result) -> str:
    return "\n".join(c.text for c in result.content if getattr(c, "text", None))


def _new(services, needle):
    return services.db.conn.execute("SELECT status FROM memories WHERE content LIKE ?", (f"%{needle}%",)).fetchone()


async def test_mcp_correction_proposes_and_your_fact_stays(services):
    mine = services.memory.remember("I live in Lisbon", kind="fact")
    aid = _answer(services, "where do I live?")
    async with Client(build_server(services), client_info=Implementation(name="Cursor", version="1")) as c:
        _text(await c.call_tool("feedback", {"answer_id": aid, "verdict": "bad", "correction": "I live in Porto"}))
    assert services.memory.get(mine.memory_id)["status"] == "active"
    assert _new(services, "Porto")["status"] != "active"
    [q] = [q for q in services.memory.review_queue() if "Porto" in q["content"]]
    assert q["source"]["label"] == "Cursor's correction of an answer, through MCP"


def test_your_own_correction_still_replaces(services):
    """The owner's path (CLI, voice) is unchanged: a correction from you is your word."""
    mine = services.memory.remember("I live in Lisbon", kind="fact")
    give(services, _answer(services, "where do I live?"), "bad", correction="I live in Porto")
    assert services.memory.get(mine.memory_id)["status"] != "active"
    assert _new(services, "Porto")["status"] == "active"


@pytest.fixture
def client(services, monkeypatch):
    monkeypatch.setenv("KBOS_API_TOKEN", TOKEN)
    return TestClient(create_app(services))


def test_rest_correction_from_a_script_proposes(client, services):
    mine = services.memory.remember("I live in Lisbon", kind="fact")
    aid = _answer(services, "where do I live?")
    r = client.post(f"/api/answers/{aid}/feedback", json={"verdict": "bad", "correction": "I live in Porto"}, headers=OWNER)
    assert r.status_code == 200, r.text
    assert services.memory.get(mine.memory_id)["status"] == "active"
    assert _new(services, "Porto")["status"] != "active"


def test_rest_correction_as_owner_replaces(client, services):
    mine = services.memory.remember("I live in Lisbon", kind="fact")
    aid = _answer(services, "where do I live?")
    r = client.post(f"/api/answers/{aid}/feedback",
                    json={"verdict": "bad", "correction": "I live in Porto", "as_owner": True}, headers=OWNER)
    assert r.status_code == 200, r.text
    assert services.memory.get(mine.memory_id)["status"] != "active"
