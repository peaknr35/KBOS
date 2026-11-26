"""M50: the model value scoreboard — pass rate per dollar, output tokens per task, real use, honest recommendations."""

from __future__ import annotations

import asyncio
import json

from kbos.evals import scoreboard as sb
from kbos.storage import activity, new_id, now


def _run(conn, prov, model, results):
    rid = new_id("eval")
    conn.execute("INSERT INTO eval_runs VALUES (?,?,?,?,?,?)", (rid, "compare", prov, model, json.dumps({"cases": len(results)}), now()))
    for passed, cost, tout in results:
        conn.execute("INSERT INTO eval_results (id, eval_run_id, case_id, area, passed, score, latency_ms, tokens, cost_usd, detail, "
                     "created_at, tokens_out) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                     (new_id("evr"), rid, "c", "chat", int(passed), float(passed), 100, 1000, cost, "{}", now(), tout))
    return rid


def test_value_per_dollar_and_output_tokens(services):
    conn = services.db.conn
    _run(conn, "anthropic", "big", [(1, 0.01, 400)] * 9 + [(0, 0.01, 400)])          # 90% at $0.01/task
    _run(conn, "openai", "small", [(1, 0.002, 150)] * 87 + [(0, 0.002, 150)] * 13)   # 87% at $0.002/task
    rows = {r["model"]: r for r in sb.from_evals(conn)}
    assert rows["anthropic/big"]["pass_rate"] == 0.9 and rows["anthropic/big"]["pass_per_dollar"] == 90.0
    assert rows["openai/small"]["output_tokens_per_task"] == 150
    rec = sb.recommend(list(rows.values()))
    assert rec["model"] == "openai/small"                    # within 5 points of the best, five times cheaper


def test_a_much_worse_cheap_model_is_not_recommended(services):
    conn = services.db.conn
    _run(conn, "anthropic", "big", [(1, 0.01, 400)] * 10)
    _run(conn, "openai", "small", [(1, 0.001, 100)] * 6 + [(0, 0.001, 100)] * 4)
    assert sb.recommend(sb.from_evals(conn))["model"] == "anthropic/big"


def test_an_unpriced_cloud_model_never_looks_free(services):
    conn = services.db.conn
    services.settings.providers["openai"].prices = {}
    _run(conn, "openai", services.settings.providers["openai"].model, [(1, 0.0, 200)] * 10)
    _run(conn, "anthropic", "big", [(1, 0.01, 400)] * 9 + [(0, 0.01, 400)])
    rows = sb.from_evals(conn, settings=services.settings)
    gem = next(r for r in rows if r["model"].startswith("openai/"))
    assert gem["unpriced"] and not gem["free"]
    assert sb.recommend(rows)["model"] == "anthropic/big"


def test_real_use_per_role(services):
    conn = services.db.conn
    for _ in range(3):
        activity(conn, "usage", "x", {"persona": "chat", "role": "writer", "provider": "ollama", "model": "qwen", "tokens_out": 100, "cost_usd": 0})
    activity(conn, "usage", "x", {"role": "coder", "provider": "anthropic", "model": "big", "tokens_out": 50, "cost_usd": 0.02})
    use = {(u["role"], u["model"]): u for u in sb.from_usage(conn)}
    assert use[("chat", "ollama/qwen")]["calls"] == 3 and use[("chat", "ollama/qwen")]["output_tokens_per_call"] == 100
    assert use[("coder", "anthropic/big")]["cost_usd"] == 0.02


def test_use_writes_the_role_into_settings(tmp_path):
    p = tmp_path / "settings.toml"
    p.write_text("[models]\ndefault = \"ollama\"\n", encoding="utf-8")
    sb.use_model(p, "coder", "anthropic/claude-sonnet-5-5")
    sb.use_model(p, "cheap", "ollama/qwen2.5:3b")
    sb.use_model(p, "coder", "openai/gpt-x")                                       # replaces, never duplicates
    text = p.read_text(encoding="utf-8")
    assert text.count("[roles.coder]") == 1 and 'provider = "openai"' in text and 'model = "gpt-x"' in text
    assert 'cheap = "ollama/qwen2.5:3b"' in text and 'default = "ollama"' in text


def test_eval_runs_record_output_tokens(services):
    from kbos.evals.runner import run_evals
    report = asyncio.run(run_evals(services, label="t", provider="stub", only="chat-small-talk-skips-notes"))
    assert report["summary"]["tokens_out"] > 0
    assert services.db.conn.execute("SELECT SUM(tokens_out) FROM eval_results").fetchone()[0] > 0


def test_the_headline_score_is_the_mean_of_measured_parts_and_says_when_one_is_missing():
    from kbos.evals.runner import headline
    full = headline({"retrieval-hard": {"grounded": 0.8}, "memory-heldout-2": {"score": 0.6}, "other": {"score": 1.0}})
    assert full == {"value": 0.7, "parts": {"retrieval": 0.8, "memory held-out": 0.6}, "complete": True}
    part = headline({"retrieval-hard": {"grounded": 0.8}})
    assert part["value"] == 0.8 and part["complete"] is False
    assert headline({"other": {"score": 1.0}}) is None      # the pass rate is never the headline


def test_a_question_no_document_answers_counts_as_right_only_when_the_evidence_is_not_strong(services, tmp_path, monkeypatch):
    import asyncio

    import yaml

    from kbos.evals import runner
    fixture = {"documents": [{"title": "Opening hours", "text": "# Opening hours\nThe shop opens at 7am and closes at 3pm, Tuesday to Sunday."}],
               "questions": [{"q": "What time does the shop open?", "gold": "Opening hours"},
                             {"q": "What is the Wi-Fi password?", "gold": None}]}
    (tmp_path / "fx.yaml").write_text(yaml.safe_dump(fixture), encoding="utf-8")
    monkeypatch.setattr(runner, "EVAL_CASES_DIR", tmp_path / "cases")
    res = asyncio.run(runner._run_case({"id": "t", "input": {"type": "retrieval_recall", "file": "fx.yaml"}}, services))
    assert res["top1"] == 1.0 and res["abstained"] == 1.0 and res["grounded"] == 1.0
    assert "held back 1/1" in res["text"]
