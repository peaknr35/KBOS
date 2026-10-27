"""tools/alphaxiv.py: worker tools mapped onto the alphaXiv MCP server (the network call itself is stubbed)."""

from __future__ import annotations

from kbos.runtime.personas import get_persona
from kbos.tools import alphaxiv


def _stub(monkeypatch, reply="Paper report text"):
    calls = []

    async def fake(name, arguments):
        calls.append((name, arguments))
        return reply
    monkeypatch.setattr(alphaxiv, "call", fake)
    return calls


async def test_search_maps_to_discover_papers_and_returns_evidence(services, monkeypatch):
    calls = _stub(monkeypatch)
    out = await services.tools.tools["paper_search"].fn(services, {"question": "sleep consolidation in LLM memory",
                                                                   "keywords": "sleep, memory, consolidation"}, None)
    name, args = calls[0]
    assert name == "discover_papers" and args["keywords"] == ["sleep", "memory", "consolidation"] and args["difficulty"] == 3
    assert out["evidence"][0]["kind"] == "paper" and "Paper report" in out["evidence"][0]["passage"]


async def test_ask_batches_queries_for_one_paper(services, monkeypatch):
    calls = _stub(monkeypatch)
    await services.tools.tools["paper_ask"].fn(services, {"paper": "2401.00001", "queries": ["dataset?", "accuracy?"]}, None)
    assert calls == [("answer_pdf_queries", {"paper": "2401.00001", "queries": ["dataset?", "accuracy?"]})]


async def test_missing_key_is_an_observation_not_a_crash(services, monkeypatch):
    monkeypatch.delenv(alphaxiv.KEY_ENV, raising=False)
    out = await services.tools.tools["paper_read"].fn(services, {"url": "https://arxiv.org/abs/2401.00001"}, None)
    assert alphaxiv.KEY_ENV in out["content"] and "evidence" not in out


def test_saving_needs_approval_and_the_worker_can_use_the_tools(services):
    reg = services.tools
    assert reg.needs_approval("paper_save", {}) and not reg.needs_approval("paper_search", {})
    persona = get_persona("alphaxiv-researcher", "researcher")
    assert persona.role == "researcher"
    for t in ("paper_search", "paper_read", "paper_ask"):
        assert reg.check(t, persona.allowed_tools) == (True, "")
