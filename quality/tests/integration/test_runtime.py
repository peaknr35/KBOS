"""Durable runtime: full pipeline, spec approval, crash recovery, budgets, tool gates, cancel, stateless stream."""

from __future__ import annotations

import json

import jsonschema
import pytest

from kbos.config import ProviderCfg
from kbos.providers.base import Chunk, Completion, Provider
from kbos.runtime import scheduler
from kbos.runtime.research import research_stream
from kbos.runtime.schemas import load_schema
from kbos.runtime.worker import worker_main
from kbos.storage import now


async def drain(svc):
    await worker_main(svc, once=True, poll=0.01, worker_id="test-worker")


def seed(svc):
    svc.knowledge.ingest_text("Quantum notes", "# Quantum\n\nQubits use superposition. Error correction is the main obstacle in 2026.")


async def test_full_run_produces_verified_cited_report(services):
    seed(services)
    run = scheduler.create_run(services, "Summarize the state of quantum error correction")
    await drain(services)
    detail = scheduler.run_detail(services, run["id"])
    assert detail["status"] == "done" and detail["stage"] == "final_report"
    assert [t["role"] for t in detail["tasks"]] == ["director", "researcher", "writer", "verifier"]
    report = detail["report"]["markdown"]
    assert "[S1]" in report and "## Sources" in report and "Quantum notes" in report
    types = [e["type"] for e in services.events.since(run["id"])]
    for t in ("stage", "step", "tool", "source", "artifact", "done"):
        assert t in types
    # every model call left a manifest matching the contract
    manifests = services.artifacts.for_run(run["id"], "manifest")
    assert len(manifests) == 4
    for m in manifests:
        jsonschema.validate(services.artifacts.read_json(m["id"]), load_schema("context-manifest"))


async def test_spec_approval_gate(services):
    services.settings.runtime.require_spec_approval = True
    run = scheduler.create_run(services, "Research local LLM runtimes")
    await drain(services)
    assert scheduler.get_run(services, run["id"])["status"] == "awaiting_input"
    scheduler.answer_task(services, run["id"], "approve")
    await drain(services)
    assert scheduler.get_run(services, run["id"])["status"] == "done"


async def test_spec_feedback_redrafts(services):
    services.settings.runtime.require_spec_approval = True
    run = scheduler.create_run(services, "Research local LLM runtimes")
    await drain(services)
    scheduler.answer_task(services, run["id"], "focus only on Ollama please")
    roles = [t["role"] for t in scheduler.run_detail(services, run["id"])["tasks"]]
    assert roles == ["director", "director"]


async def test_dead_worker_lease_is_reclaimed_and_run_finishes(services):
    seed(services)
    run = scheduler.create_run(services, "quantum error correction")
    task = scheduler.claim_next(services, "worker-that-dies")      # claimed, never executed
    assert task and task["status"] == "running"
    services.db.conn.execute("UPDATE tasks SET lease_expires_at=? WHERE id=?", ("2000-01-01T00:00:00+00:00", task["id"]))
    await drain(services)                                           # another worker picks it up
    detail = scheduler.run_detail(services, run["id"])
    assert detail["status"] == "done"
    assert detail["tasks"][0]["attempt"] == 1


async def test_budget_exhaustion_finishes_gracefully(services):
    run = scheduler.create_run(services, "anything at all", budget_tokens=1000)
    services.db.conn.execute("UPDATE runs SET tokens_used=999999 WHERE id=?", (run["id"],))
    await drain(services)
    msgs = [e["message"] for e in services.events.since(run["id"])]
    assert any("Budget exhausted" in m for m in msgs)
    assert scheduler.get_run(services, run["id"])["status"] == "done"


async def test_research_workers_leave_budget_for_the_writer(services):
    seed(services)
    run = scheduler.create_run(services, "Summarize quantum error correction", spec="# Q\n\n## Research questions\n- q", approved=True,
                               budget_tokens=10000)
    services.db.conn.execute("UPDATE runs SET tokens_used=8000 WHERE id=?", (run["id"],))   # 2,000 left: inside the 30% reserve
    await drain(services)
    tasks = {t["role"]: t["id"] for t in scheduler.run_detail(services, run["id"])["tasks"]}
    steps = {e.get("task_id") for e in services.events.since(run["id"]) if e["type"] == "step"}
    assert tasks["researcher"] not in steps and tasks["writer"] in steps    # the researcher stopped; the writer still wrote


class Scripted(Provider):
    """Replies with a fixed sequence of JSON actions."""
    replies: list[str] = []
    prompts: list[str] = []

    async def _stream(self, req):
        Scripted.prompts.append("\n".join(m["content"] for m in req.messages))
        text = Scripted.replies.pop(0) if Scripted.replies else json.dumps({"final": {"title": "x", "markdown": "x", "questions": ["q"],
                                                                                         "summary": "", "findings": [], "passed": True, "issues": []}})
        yield Chunk(delta=text)
        yield Chunk(completion=Completion(text, "scripted", "s", 10, 10))


@pytest.fixture
def scripted(services, monkeypatch):
    services.settings.providers["scripted"] = ProviderCfg(kind="stub", model="s", local=True)
    monkeypatch.setattr(services, "provider", lambda name=None, key=None: Scripted("scripted", services.settings.providers["scripted"]))
    Scripted.replies, Scripted.prompts = [], []
    return Scripted


async def test_disallowed_tool_is_refused_not_run(services, scripted):
    run = scheduler.create_run(services, "goal", spec="# G\n\n## Research questions\n- q one\n", approved=True)
    scripted.replies[:] = [json.dumps({"tool": "run_code", "args": {"code": "import os"}})]
    await drain(services)
    msgs = [e["message"] for e in services.events.since(run["id"])]
    assert any("not allowed for this agent" in m for m in msgs)
    assert not any(e["type"] == "tool" and "run_code" in e["message"] for e in services.events.since(run["id"]))


async def test_unwrapped_result_counts_as_final(services, scripted):
    """Some models (Gemini) reply with the spec itself instead of {"final": ...}: keep it, don't refuse tool 'None'."""
    run = scheduler.create_run(services, "goal")
    scripted.replies[:] = [json.dumps({"title": "Memory policies", "objective": "o", "questions": ["q one", "q two", "q three"]})]
    await drain(services)
    msgs = [e["message"] for e in services.events.since(run["id"])]
    assert not any("unknown tool" in m for m in msgs)
    assert "q three" in scheduler.get_run(services, run["id"])["spec"]


async def test_tool_requiring_approval_pauses_then_runs(services, scripted, tmp_path, monkeypatch):
    from kbos.runtime import personas
    agents = tmp_path / "agents"
    agents.mkdir()
    (agents / "planner.yaml").write_text("name: planner\nrole: researcher\nallowed_tools: [calendar_create]\nmax_steps: 3\n")
    monkeypatch.setattr(personas, "AGENTS_DIR", agents)
    run = scheduler.create_run(services, "goal", spec="# G\n\n## Research questions\n- book it\n", approved=True, persona="planner")
    scripted.replies[:] = [json.dumps({"tool": "calendar_create", "args": {"title": "Review", "start": "2026-11-02T10:00"}})]
    await drain(services)
    assert scheduler.get_run(services, run["id"])["status"] == "awaiting_input"
    assert services.db.conn.execute("SELECT COUNT(*) FROM calendar_events").fetchone()[0] == 0
    scheduler.answer_task(services, run["id"], "approve")
    await drain(services)
    assert services.db.conn.execute("SELECT COUNT(*) FROM calendar_events").fetchone()[0] == 1
    assert scheduler.get_run(services, run["id"])["status"] == "done"


async def test_cancel_stops_run(services):
    run = scheduler.create_run(services, "goal")
    scheduler.cancel_run(services, run["id"])
    await drain(services)
    assert scheduler.get_run(services, run["id"])["status"] == "canceled"
    assert scheduler.claim_next(services, "w") is None


async def test_stateless_research_stream_stages_in_order(tmp_path):
    from kbos.services import Services
    from tests.conftest import make_settings
    svc = Services(make_settings(tmp_path, server={"mode": "public"}), db_path=tmp_path / "never.sqlite")
    events = [ev async for ev in research_stream(svc, "What is retrieval augmented generation?")]
    stages = [e["stage"] for e in events if e["type"] == "stage"]
    assert stages == ["planning", "researching", "writing", "verifying"]
    assert events[-2]["type"] == "final_report" and events[-1]["type"] == "done"
    assert not (tmp_path / "never.sqlite").exists()   # public mode stores nothing


async def test_a_run_uses_the_model_it_was_given(services, monkeypatch):
    seen = []
    real = services.provider

    def spy(name=None, key=None):
        p = real(name, key)
        orig = p.complete

        async def complete(req):
            seen.append(req.model)
            return await orig(req)
        p.complete = complete
        return p
    monkeypatch.setattr(services, "provider", spy)
    run = scheduler.create_run(services, "x", spec="# x\n\n## Research questions\n- q", approved=True, provider="stub", model="stub-small")
    await drain(services)
    assert seen and set(seen) == {"stub-small"}


DONE = json.dumps({"final": {"title": "x", "markdown": "x", "summary": "", "findings": [], "passed": True, "issues": []}})


def _verdict(**kw) -> str:
    return json.dumps({"final": {"passed": False, "issues": [], "conclusion": "", "flips_if": [], "hold": "", **kw}})


async def test_a_rubric_fail_is_repaired_like_any_requirement(services, scripted):
    run = scheduler.create_run(services, "goal", spec="# G\n\n**Rubrics:** voice\n\n## Research questions\n- q one\n", approved=True)
    scripted.replies[:] = [DONE, DONE, _verdict(issues=[{"type": "requirement", "detail": "rubric voice: 'leverage' is filler"}])]
    await drain(services)
    assert any("### Rubric: voice" in p for p in scripted.prompts)          # the rubric file reached the verifier
    titles = [t["title"] for t in scheduler.run_detail(services, run["id"])["tasks"]]
    assert "Rewrite the report" in titles
    assert scheduler.get_run(services, run["id"])["status"] == "done"


async def test_publish_safety_hold_asks_you_and_feedback_revises(services, scripted):
    run = scheduler.create_run(services, "goal", spec="# G\n\n**Rubrics:** publish-safety\n\n## Research questions\n- q one\n", approved=True)
    scripted.replies[:] = [DONE, DONE, _verdict(passed=True, hold="gate 2: an internal URL")]
    await drain(services)
    detail = scheduler.run_detail(services, run["id"])
    assert detail["status"] == "blocked" and "Rewrite the report" not in [t["title"] for t in detail["tasks"]]   # never auto-fixed
    assert detail["approvals"][-1]["request"]["hold"] == "gate 2: an internal URL"
    scheduler.answer_task(services, run["id"], "drop the internal link and say it plainly")
    await drain(services)
    detail = scheduler.run_detail(services, run["id"])
    assert "Revise with your feedback" in [t["title"] for t in detail["tasks"]]
    assert detail["status"] == "done"


async def test_a_hold_without_the_publish_safety_rubric_is_ignored(services, scripted):
    run = scheduler.create_run(services, "goal", spec="# G\n\n## Research questions\n- q one\n", approved=True)
    scripted.replies[:] = [DONE, DONE, _verdict(passed=True, hold="made up")]
    await drain(services)
    assert scheduler.get_run(services, run["id"])["status"] == "done"


async def test_revise_a_finished_run_keeps_the_old_report(services):
    seed(services)
    run = scheduler.create_run(services, "Summarize quantum error correction")
    await drain(services)
    assert scheduler.get_run(services, run["id"])["status"] == "done"
    before = len(services.artifacts.for_run(run["id"], "report"))
    scheduler.revise_run(services, run["id"], "lead with the main obstacle")
    assert scheduler.get_run(services, run["id"])["status"] == "running"
    await drain(services)
    detail = scheduler.run_detail(services, run["id"])
    assert detail["status"] == "done"
    writer = next(t for t in detail["tasks"] if t["title"] == "Revise with your feedback")
    assert writer["status"] == "done"
    assert len(services.artifacts.for_run(run["id"], "report")) > before          # a new version; the old one stays
    with pytest.raises(ValueError):
        scheduler.revise_run(services, run["id"], "  ")


async def test_revise_gets_fresh_budget_when_the_run_spent_its_own(services):
    seed(services)
    run = scheduler.create_run(services, "Summarize quantum error correction", budget_tokens=10000)
    await drain(services)
    services.db.conn.execute("UPDATE runs SET tokens_used=12000 WHERE id=?", (run["id"],))   # over budget, as a real run can end
    scheduler.revise_run(services, run["id"], "shorter please")
    await drain(services)
    msgs = [e["message"] for e in services.events.since(run["id"])]
    assert scheduler.get_run(services, run["id"])["budget_tokens"] >= 12000 + scheduler.REVISE_TOKENS
    report = scheduler.run_detail(services, run["id"])["report"]["markdown"]
    assert "(empty report)" not in report and "[S" in report
    assert not any("Budget exhausted" in m for m in msgs[-10:])
