"""`kbos eval run`: run every case in evals/cases/ against a fresh, isolated database and score it.

Tracks quality AND cost: pass/fail per grader, tokens, latency, USD. Results land in eval_runs/eval_results so the
dashboard (and the next run) can show what got better or worse.
"""

from __future__ import annotations

import json
import re
import tempfile
import time
from pathlib import Path

import yaml

from ..paths import EVAL_CASES_DIR
from ..services import Services
from ..storage import new_id, now, rows, tx
from .graders import grade, verdict

CASES_DIR = EVAL_CASES_DIR


def load_cases(only: str | None = None) -> list[dict]:
    cases = []
    for f in sorted(CASES_DIR.glob("*.yaml")):
        c = yaml.safe_load(f.read_text(encoding="utf-8"))
        if only and not (c["id"].startswith(only) or c.get("area") == only):
            continue
        cases.append(c)
    return cases


def _sandbox(svc: Services, tmp: Path, provider: str | None) -> Services:
    s = svc.settings.model_copy(deep=True)
    s.paths.data_dir = str(tmp / "data")
    s.runtime.require_spec_approval = False
    if provider:
        s.models.default = provider
    return Services(s, db_path=tmp / "eval.sqlite", transport=svc.transport)


async def _run_case(case: dict, sb: Services) -> dict:
    setup = case.get("setup") or {}
    for d in setup.get("documents", []):
        sb.knowledge.ingest_text(d["title"], d["text"])
    for m in setup.get("memories", []):
        sb.memory.remember(m["text"] if isinstance(m, dict) else m, kind=(m.get("kind", "note") if isinstance(m, dict) else "note"))
    inp = case["input"]
    kind = inp.get("type", "chat")
    result: dict = {}
    if kind == "chat":
        from ..knowledge.answer import answer_stream
        done = {}
        async for ev in answer_stream(sb, inp["message"], use_web=inp.get("use_web", False)):
            if ev["type"] in ("done", "error"):
                done = ev
        if done.get("type") == "error":
            raise RuntimeError(done["message"])
        ids = set(re.findall(r"\[(S\d+)\]", done["answer"]))
        valid = {c["id"] for c in done["citations"]}
        result = {"text": done["answer"], "citations": done["citations"], "valid_citations": ids <= valid, "abstained": done["abstained"],
                  "tokens": done["usage"]["tokens_in"] + done["usage"]["tokens_out"], "cost_usd": done["usage"]["cost_usd"]}
    elif kind == "memory":
        ids = []
        for step in inp["steps"]:
            if "remember" in step:
                ids.append(sb.memory.remember(step["remember"], kind=step.get("kind", "note")).memory_id)
            elif "observe" in step:
                ds = sb.memory.observe(step["observe"])
                result.setdefault("actions", []).extend(d.action for d in ds)
                ids.extend(d.memory_id for d in ds)
            elif "correct" in step:
                ids.append(sb.memory.correct(ids[step["correct"]], step["text"]).memory_id)
        if inp.get("recall"):
            result["text"] = sb.memory.recall(inp["recall"]).text
        if ids and ids[0]:
            first = sb.memory.get(ids[0])
            result["first_confidence"] = first["confidence"] if first else None
            result["first_sources"] = len(first["sources"]) if first else 0
    elif kind == "research":
        from ..runtime.research import research_stream
        stages, final, tokens = [], {}, 0
        async for ev in research_stream(sb, inp["message"], budget_tokens=inp.get("budget_tokens", 60000), spec_md=inp.get("spec", "")):
            if ev["type"] == "stage":
                stages.append(ev["stage"])
            elif ev["type"] == "final_report":
                final = ev["data"]
            elif ev["type"] == "done":
                tokens = ev["data"].get("tokens", 0)
            elif ev["type"] == "error" and not (ev.get("data") or {}).get("tool"):   # a failed tool is an observation
                raise RuntimeError(ev["message"])
        md = final.get("markdown", "")
        cited = set(re.findall(r"\[(S\d+)\]", md))
        result = {"text": md, "stages": list(dict.fromkeys(stages)), "citations": sorted(cited),
                  "valid_citations": cited <= {s["id"] for s in final.get("sources", [])}, "tokens": tokens}
    elif kind == "board":
        from ..board import AGENT_READY
        card = sb.board.add(inp["title"], brief=inp.get("brief", ""), done_when=inp.get("done_when", ""), labels=[AGENT_READY], status="next")
        result = {"status": card["status"], "started": bool(card["run_id"]), "text": card["comments"][-1]["body"]}
    elif kind == "calendar_create_twice":
        from ..tools.calendar import create_event
        for _ in range(2):
            await create_event(sb, inp["title"], inp["start"])
        result = {"events": sb.db.conn.execute("SELECT COUNT(*) FROM calendar_events").fetchone()[0]}
    elif kind == "recovery":
        from ..runtime import scheduler
        from ..runtime.worker import worker_main
        run = scheduler.create_run(sb, inp["message"])
        t = scheduler.claim_next(sb, "dead-worker")
        sb.db.conn.execute("UPDATE tasks SET lease_expires_at='2000-01-01T00:00:00+00:00' WHERE id=?", (t["id"],))
        await worker_main(sb, once=True, poll=0.01, worker_id="eval-worker")
        reclaimed = sb.db.conn.execute("SELECT status FROM tasks WHERE id=?", (t["id"],)).fetchone()[0]
        result = {"status": scheduler.get_run(sb, run["id"])["status"], "reclaimed": reclaimed}
    else:
        raise ValueError(f"unknown case type {kind}")
    if case.get("verdict"):
        result["verdict"] = verdict(result.get("text", ""), case["verdict"])
    return result


def _variant(case: dict, v: dict) -> dict:
    """A premise-flip variant: same case, with its own setup and/or input fields swapped in."""
    return {**case, "setup": v.get("setup", case.get("setup")), "input": {**case["input"], **(v.get("input") or {})}}


async def _run_isolated(case: dict, svc: Services, provider: str | None) -> dict:
    """One case (or variant) against its own fresh temporary database."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:   # Windows: a lingering handle on eval.sqlite must not fail the run
        sb = _sandbox(svc, Path(tmp), provider)
        if case.get("judge") is False:      # the case tests something else; the judge must not decide it
            sb.settings.judge.enabled = False
        try:
            return await _run_case(case, sb)
        finally:
            sb.db.close()


async def run_evals(svc: Services, label: str = "", provider: str | None = None, only: str | None = None) -> dict:
    cases = load_cases(only)
    eval_id = new_id("eval")
    prov = provider or svc.settings.models.default
    model = svc.settings.providers[prov].model if prov in svc.settings.providers else ""
    results = []
    for case in cases:
        start = time.perf_counter()
        try:
            res = await _run_isolated(case, svc, provider)
            checks = grade(case.get("expect", {}), res)
            for v in case.get("variants") or []:   # change one premise (or only the wording) and compare with the base answer
                vres = await _run_isolated(_variant(case, v), svc, provider)
                res["tokens"] = res.get("tokens", 0) + vres.get("tokens", 0)
                res["cost_usd"] = (res.get("cost_usd") or 0.0) + (vres.get("cost_usd") or 0.0)
                checks += [{**c, "grader": f"{v['name']}:{c['grader']}"} for c in grade(v.get("expect", {}), vres, base=res)]
            err = None
        except Exception as exc:  # noqa: BLE001 - a crashing case is a failing case
            res, checks, err = {}, [{"grader": "ran", "passed": False, "detail": str(exc)[:300]}], str(exc)
        latency = int((time.perf_counter() - start) * 1000)
        passed = all(c["passed"] for c in checks) and bool(checks)
        results.append({"case_id": case["id"], "area": case.get("area", ""), "passed": passed,
                        "score": round(sum(c["passed"] for c in checks) / max(1, len(checks)), 3), "latency_ms": latency,
                        "tokens": res.get("tokens", 0), "cost_usd": res.get("cost_usd", 0.0) or 0.0,
                        "detail": {"checks": checks, "error": err, "output": (res.get("text") or "")[:500]}})
    summary = {"cases": len(results), "passed": sum(r["passed"] for r in results),
               "pass_rate": round(sum(r["passed"] for r in results) / max(1, len(results)), 3),
               "tokens": sum(r["tokens"] for r in results), "cost_usd": round(sum(r["cost_usd"] for r in results), 6),
               "avg_latency_ms": int(sum(r["latency_ms"] for r in results) / max(1, len(results)))}
    previous = _latest(svc)
    with tx(svc.db.conn):
        svc.db.conn.execute("INSERT INTO eval_runs VALUES (?,?,?,?,?,?)", (eval_id, label, prov, model, json.dumps(summary), now()))
        for r in results:
            svc.db.conn.execute("INSERT INTO eval_results VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                                (new_id("evr"), eval_id, r["case_id"], r["area"], int(r["passed"]), r["score"], r["latency_ms"],
                                 r["tokens"], r["cost_usd"], json.dumps(r["detail"]), now()))
    return {"id": eval_id, "label": label, "provider": prov, "model": model, "summary": summary, "results": results,
            "diff": diff(previous, results) if previous else None}


def _latest(svc) -> dict | None:
    r = svc.db.conn.execute("SELECT id FROM eval_runs ORDER BY created_at DESC LIMIT 1").fetchone()
    return eval_detail(svc, r[0]) if r else None


def eval_detail(svc, eval_id: str) -> dict | None:
    r = svc.db.conn.execute("SELECT * FROM eval_runs WHERE id=?", (eval_id,)).fetchone()
    if not r:
        return None
    res = rows(svc.db.conn.execute("SELECT * FROM eval_results WHERE eval_run_id=? ORDER BY case_id", (eval_id,)).fetchall(), ("detail",))
    return {**dict(r), "summary": json.loads(r["summary"]), "results": res}


def diff(previous: dict, results: list[dict]) -> dict:
    before = {r["case_id"]: bool(r["passed"]) for r in previous["results"]}
    fixed = [r["case_id"] for r in results if r["passed"] and before.get(r["case_id"]) is False]
    broke = [r["case_id"] for r in results if not r["passed"] and before.get(r["case_id"]) is True]
    new = [r["case_id"] for r in results if r["case_id"] not in before]
    prev_s = previous["summary"]
    return {"against": previous["id"], "fixed": fixed, "regressed": broke, "new": new,
            "pass_rate_delta": round(sum(r["passed"] for r in results) / max(1, len(results)) - prev_s.get("pass_rate", 0), 3),
            "tokens_delta": sum(r["tokens"] for r in results) - prev_s.get("tokens", 0)}


def print_report(rep: dict) -> None:
    s = rep["summary"]
    print(f"\nEval {rep['id']}  provider={rep['provider']} model={rep['model']}  label={rep['label'] or '-'}\n")
    for r in rep["results"]:
        mark = "PASS" if r["passed"] else "FAIL"
        print(f"  {mark}  {r['case_id']:<32} score={r['score']:.2f}  {r['latency_ms']:>6} ms  {r['tokens']:>6} tok")
        if not r["passed"]:
            for c in r["detail"]["checks"]:
                if not c["passed"]:
                    print(f"        ✗ {c['grader']} {c['detail']}")
    print(f"\n  {s['passed']}/{s['cases']} passed ({s['pass_rate']:.0%})  tokens={s['tokens']}  cost=${s['cost_usd']:.4f}  avg={s['avg_latency_ms']} ms")
    d = rep.get("diff")
    if d:
        print(f"  vs {d['against']}: pass rate {d['pass_rate_delta']:+.0%}, tokens {d['tokens_delta']:+d}"
              + (f", fixed {d['fixed']}" if d["fixed"] else "") + (f", REGRESSED {d['regressed']}" if d["regressed"] else ""))
