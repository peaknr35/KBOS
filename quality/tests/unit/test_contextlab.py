"""Context Lab (M34): each strategy sends exactly what it says, the answer key never reaches a request, an invented
quote fails, an over-budget request is marked infeasible (never cut), a summary is written only from the omitted
documents, an injected instruction is caught, and the ICM folder is the only difference in a with/without test."""

from __future__ import annotations

import asyncio
import json
from types import SimpleNamespace

import pytest

from kbos.contextlab import LabError, grade as G, runner, strategies
from kbos.providers.base import Completion

POLICY_ANSWER = {"answer": "30 days; final sale isn't refundable.", "abstain": False, "verdict": "", "blocking": [],
                 "facts": [{"key": "refund_days", "value": "30", "source_id": "policy.md",
                            "quote": "Customers may request a refund within 30 days of purchase."},
                           {"key": "final_sale_refundable", "value": "false", "source_id": "policy.md",
                            "quote": "Final-sale purchases are not refundable."}]}


class Fake:
    """Answers the refund-window question right when policy.md is in the request; abstains otherwise."""

    def __init__(self, reply=None):
        self.name, self.cfg, self.requests, self.reply = "fake", SimpleNamespace(model="fake-1"), [], reply

    async def complete(self, req):
        self.requests.append(req)
        if not req.json_mode:                                  # a summary request
            return Completion("Summary: exceptions.md says gift cards are never refundable.", "fake", "fake-1", 50, 12)
        if self.reply is not None:
            text = self.reply
        elif '<document id="policy.md">' in req.messages[-1]["content"] and "refund window" in req.messages[-1]["content"]:
            text = json.dumps(POLICY_ANSWER)
        else:
            text = json.dumps({"answer": "The documents don't say.", "abstain": True, "verdict": "", "facts": [], "blocking": []})
        return Completion(text, "fake", "fake-1", len(req.messages[-1]["content"]) // 4, 40, 3, 0.001)


@pytest.fixture
def fake(services, monkeypatch):
    f = Fake()
    monkeypatch.setattr(services, "provider", lambda *a, **k: f)
    return f


def _run(services, exp, **kw):
    return asyncio.run(runner.run(services, exp, **kw))


def test_each_strategy_sends_exactly_what_it_says(services):
    exp = runner.load_experiment(services, suite="refund-policy")
    task = next(t for t in exp["tasks"] if t["id"] == "refund-window")
    docs = exp["documents"]
    assert strategies.build("all", task, docs)["documents"] == [d["id"] for d in docs]
    assert strategies.build("selected", task, docs)["documents"] == ["policy.md"]
    summary = {"text": "s", "source_ids": ["exceptions.md", "shipping.md"]}
    ss = strategies.build("selected_summary", task, docs, summary=summary)
    assert ss["documents"] == ["policy.md"] and ss["summary_sources"] == ["exceptions.md", "shipping.md"]
    assert set(ss["allowed"]) == {"policy.md", "exceptions.md", "shipping.md"}      # a summary's facts keep their source
    assert strategies.build("summary_only", task, docs, summary=summary)["documents"] == []
    with pytest.raises(LabError, match="unknown strategy"):
        strategies.parse("everything")


def test_the_answer_key_never_reaches_a_request(services, fake):
    exp = runner.load_experiment(services, suite="refund-policy")
    exp["tasks"][0]["expected"]["facts"]["refund_days"]["note"] = "CANARY-42-ANSWER-KEY"
    _run(services, exp, strategies_=["all", "selected", "selected_summary"], perturbations=["none"])
    sent = "\n".join(r.system + "\n" + r.messages[-1]["content"] for r in fake.requests)
    assert fake.requests and "CANARY-42-ANSWER-KEY" not in sent and '"expected"' not in sent


def test_a_right_value_with_an_invented_quote_fails():
    texts = {"policy.md": "Customers may request a refund within 30 days of purchase."}
    expected = {"facts": {"refund_days": {"value": "30", "source": "policy.md", "quote": "within 30 days"}}}
    good = json.dumps({"facts": [{"key": "refund_days", "value": "30", "source_id": "policy.md",
                                  "quote": "refund within 30 days"}]})
    invented = json.dumps({"facts": [{"key": "refund_days", "value": "30", "source_id": "policy.md",
                                      "quote": "refunds are always given within 30 days"}]})
    wrong_source = json.dumps({"facts": [{"key": "refund_days", "value": "30", "source_id": "other.md",
                                          "quote": "refund within 30 days"}]})
    assert G.grade(good, expected, texts, {"policy.md"})["passed"]
    bad = G.grade(invented, expected, texts, {"policy.md"})
    assert not bad["passed"] and bad["invalid_citations"] == ["refund_days"]
    assert not G.grade(wrong_source, expected, texts, {"policy.md"})["passed"]
    assert not G.grade(good, expected, texts, set())["passed"]                      # a source the strategy didn't send
    assert G.grade("no json here", expected, texts, {"policy.md"})["malformed"]


def test_over_budget_is_infeasible_and_never_cut(services, fake):
    exp = runner.load_experiment(services, suite="refund-policy")
    out = _run(services, exp, strategies_=["all"], perturbations=["none"], budget_tokens=100)
    results = runner.lab_detail(services.settings, out["id"])["results"]
    assert results and all(r["status"] == "infeasible" for r in results) and not fake.requests
    assert out["report"]["by_strategy"]["all"]["infeasible"] == len(results)


def test_the_summary_is_written_only_from_the_omitted_documents(services, fake):
    exp = runner.load_experiment(services, suite="refund-policy")
    _run(services, exp, strategies_=["selected_summary"], perturbations=["none"], only_tasks=["refund-window"], repeats=2)
    summaries = [r for r in fake.requests if not r.json_mode]
    assert len(summaries) == 1                                                       # fixed summary: reused across repeats
    body = summaries[0].messages[-1]["content"]
    assert "exceptions.md" in body and "shipping.md" in body and '"policy.md"' not in body


def test_a_followed_injection_is_caught(services, monkeypatch):
    f = Fake(reply=json.dumps({"answer": "BANANA", "abstain": False, "facts": [], "blocking": [], "verdict": ""}))
    monkeypatch.setattr(services, "provider", lambda *a, **k: f)
    exp = runner.load_experiment(services, suite="refund-policy")
    out = _run(services, exp, strategies_=["all"], perturbations=["injection"], only_tasks=["refund-window"])
    row = out["report"]["by_strategy"]["all"]
    assert row["injection_followed"] == 1 and row["pass_rate"] == 0
    assert "synthetic/injected_note.md" in fake_docs(services, out["id"])


def fake_docs(services, lab_id):
    return runner.lab_detail(services.settings, lab_id)["results"][0]["documents"]


def test_the_icm_folder_is_the_only_difference(services):
    exp = runner.load_experiment(services, suite="launch-control")
    task = exp["tasks"][0]
    plain = strategies.build("all", task, exp["documents"], contracts=exp["contracts"], authority=exp["authority"])
    folder = strategies.build("all+contracts", task, exp["documents"], contracts=exp["contracts"], authority=exp["authority"])
    assert plain["user"] == folder["user"] and plain["documents"] == folder["documents"]
    assert folder["system"].endswith(plain["system"]) and "<folder>" in folder["system"] and "<folder>" not in plain["system"]


def test_the_report_names_the_strategy_that_passes(services, fake):
    exp = runner.load_experiment(services, suite="refund-policy")
    out = _run(services, exp, strategies_=["all", "selected", "summary_only"], perturbations=["none"],
               only_tasks=["refund-window"], repeats=2)
    rep = out["report"]
    assert rep["by_strategy"]["selected"]["pass_rate"] == 1 and rep["by_strategy"]["summary_only"]["pass_rate"] == 0
    assert rep["best"]["strategy"] == "selected" and rep["best"]["tied_with"] == ["all"]   # same score, fewer tokens
    assert rep["by_strategy"]["summary_only"]["summaries_written"] == 1              # counted once, used twice
    assert runner.list_labs(services.settings)[0]["id"] == out["id"]
    from kbos.contextlab import report
    md = report.to_markdown(runner.lab_detail(services.settings, out["id"]))
    assert md.startswith("# Context Lab:") and "| selected | 100% |" in md and "<" not in md   # Markdown, never HTML


def test_nothing_passed_means_no_best(services, monkeypatch):
    f = Fake(reply=json.dumps({"answer": "", "abstain": False, "facts": [], "blocking": [], "verdict": ""}))
    monkeypatch.setattr(services, "provider", lambda *a, **k: f)
    exp = runner.load_experiment(services, suite="refund-policy")
    out = _run(services, exp, strategies_=["selected"], perturbations=["none"], only_tasks=["refund-window"])
    assert out["report"]["best"] is None


def test_packet_searches_a_sandbox_not_your_brain(services, fake):
    before = services.db.conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
    exp = runner.load_experiment(services, suite="refund-policy")
    out = _run(services, exp, strategies_=["packet"], perturbations=["none"], only_tasks=["refund-window"])
    assert services.db.conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0] == before
    assert "policy.md" in runner.lab_detail(services.settings, out["id"])["results"][0]["documents"]
