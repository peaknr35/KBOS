"""M67 reasoning gate: the verifier's scope check and honest close, the review's scope/unverified categories, the
reasoning-gate rubric, and sleep syntheses that say they are a model's reading, all the way to a nudge."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from kbos.memory.loop.consolidate import consolidate
from kbos.providers.base import Completion
from kbos.review import core
from kbos.runtime import rubrics, scheduler
from kbos.runtime.schemas import coerce, validate

REPORT = "# Launch?\n\nYou have six months of runway [S1].\n\n## Sources\n- [S1]"


def test_scope_and_missing_output_are_verifier_issue_types_now():
    out = coerce("verifier", {"passed": False, "issues": [{"type": "scope", "detail": "adds a hiring plan nobody asked for"},
                                                          {"type": "missing_output", "detail": "plan.md never written"}]})
    assert [i["type"] for i in out["issues"]] == ["scope", "missing_output"]
    assert validate("verifier", out) is None


def test_the_close_is_kept_and_an_unknown_bin_means_not_yet_checked():
    out = coerce("verifier", {"passed": True, "close": {"observed": ["runway is six months [S1]"], "inferred": ["launch now"],
                                                        "residual": [{"item": "costs stay flat", "bin": "irreducible"},
                                                                     {"item": "Q3 revenue", "bin": "maybe"}, "a bare string"]}})
    assert out["close"]["residual"] == [{"item": "costs stay flat", "bin": "irreducible"},
                                        {"item": "Q3 revenue", "bin": "verification"},
                                        {"item": "a bare string", "bin": "verification"}]
    assert validate("verifier", out) is None
    assert "close" not in coerce("verifier", {"passed": True})


def test_residuals_are_written_into_the_report_as_not_yet_checked(services):
    run = scheduler.create_run(services, "Launch?", spec="# Launch?\n\n## Research questions\n- q", approved=True)
    services.artifacts.save(run["id"], None, "report", "Launch?", {"title": "Launch?", "markdown": REPORT})
    art = scheduler._rests_on(services, run["id"], {"issues": [], "flips_if": [],
                                                    "close": {"residual": [{"item": "costs stay flat", "bin": "verification"}]}})
    md = services.artifacts.read_json(art["id"])["markdown"]
    assert "Not yet checked (verification): costs stay flat" in md and md.index("What this rests on") < md.index("## Sources")


def test_review_accepts_scope_and_unverified_findings_and_they_never_block_alone():
    raw = json.dumps({"findings": [{"severity": "warning", "category": "scope", "file": "a.py", "title": "unasked refactor"},
                                   {"severity": "warning", "category": "unverified", "file": "b.py", "title": "tests claimed"}]})
    data = core.parse(raw)
    assert {f["category"] for f in data["findings"]} == {"scope", "unverified"} <= set(core.CATEGORIES)
    assert core.verdict(data) == []


def test_review_intent_comes_only_from_a_commit_range():
    assert core.intent(["HEAD"]) == "" and core.intent(["--cached"]) == ""


def test_reasoning_gate_rubric_ships_with_its_contract():
    text = rubrics.load("reasoning-gate")
    assert "## Output contract" in text and "Kill-condition" in text and "irreducible" in text


async def test_sleep_synthesis_says_it_is_not_a_stated_fact_and_the_nudge_keeps_it(services):
    m = services.memory
    for t in ("The ledger runs on Postgres", "Invoices are reconciled in the ledger every Friday",
              "Ledger exports run nightly", "The kitchen website uses static hosting", "Weekly reviews happen on Monday"):
        m.remember(t, kind="fact")                 # synthesis needs at least five memories
    ids = [r[0] for r in services.db.conn.execute("SELECT id FROM memories LIMIT 2")]

    class LLM:
        async def complete(self, req):
            return Completion(text=json.dumps({"insights": [{"title": "Ledger is central", "body": "x " * 400, "ids": ids}]}),
                              provider="fake", model="m", tokens_in=1, tokens_out=1, cost_usd=0.0)
    services.provider = lambda *a, **k: LLM()
    await consolidate(services, use_llm=True)
    body = services.db.conn.execute("SELECT body FROM insights WHERE kind='synthesis'").fetchone()[0]
    assert "(Sleep synthesis, not a stated fact. Read: " in body

    from kbos.proactive.collect import patterns
    nudge = [c for c in patterns(services, datetime.now(timezone.utc)) if c.title == "Ledger is central"]
    assert nudge and "Sleep synthesis, not a stated fact" in nudge[0].body       # survives the 600-character cut


def test_recall_packet_keeps_provenance_labels_in_recalled_text(services):
    from kbos.memory.loop.consolidate import link
    m = services.memory
    m.remember("I live in Lisbon")
    m.remember("I live in Madrid")                                              # supersedes Lisbon -> OLD on history query
    m.observe("I live in Berlin.")                                              # implicit contradiction -> DISPUTED
    m.remember("For this demo, use bullet points", kind="preference")           # M66 -> exception
    a = m.remember("Billing runs on Stripe", kind="fact")
    b = m.remember("Reconciliation happens on Friday", kind="note")
    link(services.db.conn, a.memory_id, b.memory_id, 0.9, "shared")             # associative synapse -> linked
    les = m.remember("Lesson from the research run on billing: done with 1 researcher, 0 repair cycle(s).",
                     kind="note", source=("lesson", "run_1"))
    if les.action == "propose":
        m.approve(les.memory_id)

    hist = m.recall("where did I live before?").text
    assert "[fact, OLD]" in hist
    assert "[fact, DISPUTED]" in hist
    assert "[preference, exception]" in m.recall("bullet points for this demo").text
    assert ", linked)" in m.recall("Billing runs on Stripe").text
    assert "Lesson from the research run on billing" in m.recall("research run on billing").text

