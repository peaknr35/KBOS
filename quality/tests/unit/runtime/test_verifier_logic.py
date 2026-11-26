"""The verifier checks reasoning, not just citations: logic / causal issues fail a report, assumptions don't, and a passed
report gets a "What this rests on" section (conclusion, assumptions, what would flip it)."""

from __future__ import annotations

from types import SimpleNamespace

from kbos.runtime import roles, scheduler
from kbos.runtime.schemas import coerce

ITEMS = [{"id": "S1", "title": "Runway note", "location": "notes/runway.md", "date": "", "passage": "Six months of runway."}]
REPORT = "# Launch?\n\nYou have six months of runway [S1]. So launching now is financially justified.\n\n## Sources\n- [S1]"


def _ctx(services):
    return SimpleNamespace(svc=services, input={"evidence_items": ITEMS, "report_md": REPORT, "spec_md": "# Launch?"},
                           emit=lambda *a, **k: None)


def _model_says(monkeypatch, verdict: dict):
    async def fake(ctx, text, shape, *a, **k):
        assert "logic:" in text and "flips_if" in shape  # the reasoning check is asked for
        return coerce("verifier", verdict), []
    monkeypatch.setattr(roles, "run_turn_loop", fake)


def test_reasoning_issue_types_survive_and_unknown_ones_are_dropped():
    out = coerce("verifier", {"passed": False, "issues": [{"type": "logic", "detail": "runway alone doesn't justify it"},
                                                          {"type": "vibes", "detail": "x"}],
                              "flips_if": ["a", "b", "c", "d"], "conclusion": "launch now"})
    assert [i["type"] for i in out["issues"]] == ["logic"] and out["flips_if"] == ["a", "b", "c"]


async def test_a_conclusion_that_does_not_follow_fails(services, monkeypatch):
    _model_says(monkeypatch, {"passed": False, "issues": [{"type": "logic", "detail": "runway alone doesn't justify a launch"}]})
    out = await roles.run_verifier(_ctx(services))
    assert out["passed"] is False and out["issues"][0]["type"] == "logic"


async def test_assumptions_alone_pass_and_are_written_into_the_report(services, monkeypatch):
    _model_says(monkeypatch, {"passed": False, "conclusion": "Launch now",
                              "issues": [{"type": "assumption", "detail": "costs stay flat for six months"}],
                              "flips_if": ["runway drops to two months"]})
    out = await roles.run_verifier(_ctx(services))
    assert out["passed"] is True

    run = scheduler.create_run(services, "Launch?", spec="# Launch?\n\n## Research questions\n- q", approved=True)
    services.artifacts.save(run["id"], None, "report", "Launch?", {"title": "Launch?", "markdown": REPORT})
    art = scheduler._rests_on(services, run["id"], out)
    md = services.artifacts.read_json(art["id"])["markdown"]
    assert "## What this rests on" in md and "Assumes: costs stay flat" in md and "Would change if: runway drops" in md
    assert md.index("## What this rests on") < md.index("## Sources")      # Sources stays last


def test_nothing_to_add_leaves_the_report_alone(services):
    run = scheduler.create_run(services, "x", spec="# x\n\n## Research questions\n- q", approved=True)
    assert scheduler._rests_on(services, run["id"], {"issues": [], "flips_if": []}) is None
