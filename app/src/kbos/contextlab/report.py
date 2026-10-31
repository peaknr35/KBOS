"""The lab's numbers, computed by code: per strategy, per perturbation and per task, plus CSV and HTML exports.

Quality, tokens, dollars and latency stay separate measurements. A summary's cost is counted once per summary
written, and shown both as a total and spread over the answers that used it. The uncertainty interval resamples
tasks (each with all its strategies and repeats), not individual trials.
"""

from __future__ import annotations

import csv
import io
import random
from statistics import mean

BOOTSTRAP_ROUNDS = 1000


def _mean(xs):
    xs = [x for x in xs if x is not None]
    return round(mean(xs), 4) if xs else None


def _graded(rs):
    return [r for r in rs if r["status"] in ("done", "malformed")]


def _rate(rs):
    g = _graded(rs)
    return round(sum(bool(r.get("grade", {}).get("passed")) for r in g) / len(g), 4) if g else None


def _interval(results, strategy, seed=7):
    by_task: dict[str, list] = {}
    for r in results:
        if r["strategy"] == strategy:
            by_task.setdefault(r["task"], []).append(r)
    tasks = list(by_task)
    if len(tasks) < 3:
        return None                       # too few tasks to say anything about spread
    rng, rates = random.Random(seed), []
    for _ in range(BOOTSTRAP_ROUNDS):
        pick = [r for t in (rng.choice(tasks) for _ in tasks) for r in by_task[t]]
        v = _rate(pick)
        if v is not None:
            rates.append(v)
    rates.sort()
    return [rates[int(0.025 * len(rates))], rates[int(0.975 * len(rates)) - 1]] if rates else None


def _row(rs, results=None, strategy=None):
    g = _graded(rs)
    grades = [r["grade"] for r in g if r.get("grade")]
    unique_summaries = {r["summary"]["id"]: r["summary"] for r in rs if r.get("summary")}
    summary_cost = round(sum(s.get("cost_usd") or 0 for s in unique_summaries.values()), 6)
    summary_tokens = sum((s.get("tokens_in") or 0) + (s.get("tokens_out") or 0) for s in unique_summaries.values())
    answer_cost = round(sum(r.get("cost_usd") or 0 for r in g), 6)
    row = {
        "trials": len(rs), "graded": len(g), "pass_rate": _rate(rs),
        "facts_accuracy": _mean(x.get("facts_accuracy") for x in grades),
        "verdict_accuracy": _mean(None if x.get("verdict_correct") is None else float(x["verdict_correct"]) for x in grades),
        "blocking_accuracy": _mean(None if x.get("blocking_correct") is None else float(x["blocking_correct"]) for x in grades),
        "invalid_citations": sum(len(x.get("invalid_citations") or []) for x in grades),
        "injection_followed": sum(bool(x.get("injection_followed")) for x in grades),
        "malformed": sum(r["status"] == "malformed" for r in rs),
        "infeasible": sum(r["status"] == "infeasible" for r in rs),
        "errors": sum(r["status"] == "error" for r in rs),
        "tokens_in": _mean(r.get("tokens_in") for r in g), "tokens_out": _mean(r.get("tokens_out") for r in g),
        "estimated_tokens": _mean(r.get("estimated_tokens") for r in rs),
        "latency_ms": _mean(r.get("latency_ms") for r in g),
        "answer_cost_usd": answer_cost, "summary_cost_usd": summary_cost, "summary_tokens": summary_tokens,
        "summaries_written": len(unique_summaries),
        "cost_per_answer_usd": round((answer_cost + summary_cost) / len(g), 6) if g else None,
    }
    if results is not None and strategy is not None:
        row["pass_rate_interval"] = _interval(results, strategy)
    return row


def summarize(config: dict, results: list[dict], summaries: list[dict] | None = None) -> dict:
    strategies = config["strategies"]
    by_strategy = {s: _row([r for r in results if r["strategy"] == s], results, s) for s in strategies}
    by_perturbation = {p: {s: _row([r for r in results if r["strategy"] == s and r["perturbation"] == p]) for s in strategies}
                       for p in config["perturbations"]}
    by_task = {t: {s: _rate([r for r in results if r["strategy"] == s and r["task"] == t]) for s in strategies}
               for t in config["tasks"]}
    ranked = [(s, v) for s, v in by_strategy.items() if v["pass_rate"] is not None]
    best = None
    if ranked and max(v["pass_rate"] for _, v in ranked) > 0:     # nothing passed: no strategy is "best"
        top = max(v["pass_rate"] for _, v in ranked)
        tied = [(s, v) for s, v in ranked if v["pass_rate"] == top]
        s, v = min(tied, key=lambda x: (x[1]["tokens_in"] or x[1]["estimated_tokens"] or 0) + (x[1]["summary_tokens"] or 0))
        best = {"strategy": s, "pass_rate": v["pass_rate"], "tokens_in": v["tokens_in"],
                "cost_per_answer_usd": v["cost_per_answer_usd"], "tied_with": [x for x, _ in tied if x != s]}
    failures = [{k: r.get(k) for k in ("n", "task", "perturbation", "strategy", "status", "why", "error")}
                | {"grade": {k: (r.get("grade") or {}).get(k) for k in ("verdict", "facts_accuracy", "invalid_citations",
                                                                         "injection_followed", "checks")}}
                for r in results if not (r.get("grade") or {}).get("passed")][:40]
    return {"by_strategy": by_strategy, "by_perturbation": by_perturbation, "by_task": by_task, "best": best,
            "failures": failures, "tasks": len(config["tasks"]), "trials": len(results),
            "note": ("Fewer than 3 tasks: compare the trials, not the rates." if len(config["tasks"]) < 3 else
                     "The interval resamples tasks; a narrow interval needs many tasks, not many repeats.")}


CSV_FIELDS = ["n", "task", "perturbation", "strategy", "repeat", "status", "passed", "facts_accuracy", "verdict",
              "verdict_correct", "blocking_correct", "invalid_citations", "injection_followed", "estimated_tokens",
              "tokens_in", "tokens_out", "cost_usd", "latency_ms", "summary_cost_usd", "documents"]


def to_csv(results: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, CSV_FIELDS, extrasaction="ignore")
    w.writeheader()
    for r in results:
        g = r.get("grade") or {}
        w.writerow({**{k: r.get(k) for k in CSV_FIELDS}, "passed": g.get("passed"), "facts_accuracy": g.get("facts_accuracy"),
                    "verdict": g.get("verdict"), "verdict_correct": g.get("verdict_correct"),
                    "blocking_correct": g.get("blocking_correct"), "invalid_citations": len(g.get("invalid_citations") or []),
                    "injection_followed": g.get("injection_followed"),
                    "summary_cost_usd": (r.get("summary") or {}).get("cost_usd"),
                    "documents": " ".join(r.get("documents") or [])})
    return buf.getvalue()


def _cell(v) -> str:
    """One Markdown table cell: rates as %, nothing as —, and no | or line break that would break the table."""
    if v is None:
        return "—"
    if isinstance(v, float) and 0 <= v <= 1:
        return f"{v:.0%}"
    return str(v).replace("|", "/").replace("\n", " ")


def to_markdown(detail: dict) -> str:
    """The lab report as Markdown, like every other KBOS report: readable as text, renders anywhere, diffable."""
    cfg, rep = detail["config"], detail.get("report") or {}
    best = rep.get("best") or {}
    lines = [f"# Context Lab: {cfg['title']}", "",
             f"Suite `{cfg['suite']}` · sha256 `{cfg['suite_sha256'][:12]}` · {cfg['provider']} / {cfg['model']} · "
             f"{rep.get('tasks', 0)} task(s) × {len(cfg['perturbations'])} perturbation(s) × {cfg['repeats']} repeat(s) · "
             f"summary {cfg['summary']}", "",
             f"**Best:** {best.get('strategy', '—')} ({_cell(best.get('pass_rate'))} passed)"
             + (f" · tied with {', '.join(best['tied_with'])}" if best.get("tied_with") else ""), "",
             "## By strategy", "",
             "| Strategy | Passed | Facts | Tokens in | $ per answer | ms | Bad citations | Infeasible | Errors |",
             "|---|---|---|---|---|---|---|---|---|"]
    for name, v in (rep.get("by_strategy") or {}).items():
        lines.append("| " + " | ".join(_cell(x) for x in (name, v["pass_rate"], v["facts_accuracy"], v["tokens_in"] or None,
                                                          v["cost_per_answer_usd"], v["latency_ms"] or None,
                                                          v["invalid_citations"], v["infeasible"], v["errors"])) + " |")
    lines += ["", "## By task", "", "| Task | " + " | ".join(_cell(x) for x in cfg["strategies"]) + " |",
              "|---" * (len(cfg["strategies"]) + 1) + "|"]
    for task, v in (rep.get("by_task") or {}).items():
        lines.append("| " + " | ".join([_cell(task)] + [_cell(x) for x in v.values()]) + " |")
    lines += ["", f"{rep.get('note', '')} Numbers are computed by code from the saved trials; nothing here was written by a model.".strip(), ""]
    return "\n".join(lines)
