"""Run a lab: every task × perturbation × strategy × repeat, as fresh requests in a seeded random order.

Nothing touches your brain: the `packet` strategy searches a throwaway sandbox the corpus is copied into. Each trial is
saved with its exact request, the reply, provider-reported usage and its grade, under data/runs/<ctx-id>/.
"""

from __future__ import annotations

import json
import random
import tempfile
import time
from pathlib import Path

from ..providers.base import ChatRequest, ProviderError
from ..storage.db import new_id, now
from . import LabError, corpus as _corpus, perturb, strategies
from .grade import grade

ANSWER_MAX_TOKENS = 1200
SUMMARY_MAX_TOKENS = 900


def _write(path: Path, value) -> None:
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding="utf-8")


def labs_dir(settings) -> Path:
    return Path(settings.paths.data_dir) / "runs"


def load_experiment(svc, *, suite: str | None = None, project: str | None = None, tasks_file: str | None = None) -> dict:
    """The suite (a shipped/your folder) or a client audit (one KBOS project's documents + your tasks file)."""
    if suite:
        return _corpus.load_suite(_corpus.find_suite(suite, svc.settings.paths.data_dir))
    if project:
        if not tasks_file:
            raise LabError("a project audit needs --tasks <file.yaml> with the questions and their answer key")
        docs = _corpus.project_corpus(svc.db.conn, project)
        tasks = _corpus.load_tasks_file(Path(tasks_file), docs)
        exp = {"name": f"project:{project}", "title": f"Audit of {project}", "description": "", "documents": docs,
               "contracts": [], "distractors": [], "tasks": tasks, "strategies": [], "perturbations": ["none"],
               "authority": ""}
        exp["sha256"] = _corpus.digest({"documents": docs, "tasks": tasks})
        return exp
    raise LabError("name a suite or a project")


def _packets(svc, corpora: dict[str, list[dict]], tasks: list[dict], provider: str | None) -> dict:
    """KBOS's own search over each perturbed corpus, in a sandbox: {(perturbation, task id): [{id, text}]}."""
    from ..evals.runner import _sandbox
    out = {}
    for pert, docs in corpora.items():
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            sb = _sandbox(svc, Path(tmp), provider)
            try:
                for d in docs:
                    sb.knowledge.ingest_text(d["id"], d["text"])
                for t in tasks:
                    packet = sb.knowledge.evidence(t["question"])
                    merged: dict[str, list[str]] = {}
                    for item in packet.items:
                        merged.setdefault(item.title, []).append(item.passage.strip())
                    out[(pert, t["id"])] = [{"id": k, "text": "\n…\n".join(v)} for k, v in merged.items()]
            finally:
                sb.db.close()
    return out


def plan(exp: dict, strategies_: list[str] | None, perturbations: list[str] | None, repeats: int,
         only_tasks: list[str] | None = None) -> dict:
    strats = list(strategies_ or exp.get("strategies") or strategies.DEFAULT)
    for s in strats:
        strategies.parse(s)
    if any(strategies.parse(s)[1] for s in strats) and not exp["contracts"]:
        raise LabError(f"{exp['name']} has no contracts/ folder, so +contracts has nothing to add")
    perts = list(perturbations or exp.get("perturbations") or ["none"])
    tasks = [t for t in exp["tasks"] if not only_tasks or t["id"] in only_tasks]
    if not tasks:
        raise LabError("no tasks match")
    repeats = max(1, min(int(repeats), 20))
    return {"strategies": strats, "perturbations": perts, "tasks": tasks, "repeats": repeats,
            "trials": len(tasks) * len(perts) * len(strats) * repeats}


def corpora_for(exp: dict, tasks: list[dict], perts: list[str]) -> tuple[dict, dict]:
    corpora, records = {}, {}
    selected = sorted({s for t in tasks for s in t.get("selected", [])})
    for p in perts:
        corpora[p], records[p] = perturb.apply(p, exp["documents"], exp["distractors"], selected)
    return corpora, records


def preview(svc, exp: dict, task_id: str, strategies_: list[str] | None = None, perturbation: str = "none",
            provider: str | None = None) -> list[dict]:
    """The submitted inputs each strategy would send for one task, without calling a model. A summary strategy shows
    a placeholder: its summary is written at run time (and saved with the run)."""
    task = next((t for t in exp["tasks"] if t["id"] == task_id), None)
    if not task:
        raise LabError(f"no task {task_id!r}")
    p = plan(exp, strategies_, [perturbation], 1, [task_id])
    corpora, _ = corpora_for(exp, [task], [perturbation])
    docs = corpora[perturbation]
    packets = _packets(svc, corpora, [task], provider) if any(strategies.parse(s)[0] == "packet" for s in p["strategies"]) else {}
    out = []
    for s in p["strategies"]:
        base, _ = strategies.parse(s)
        summary = None
        if base in ("selected_summary", "summary_only"):
            src = [d for d in docs if base == "summary_only" or d["id"] not in set(task.get("selected", []))]
            summary = {"text": "(written by the model when the lab runs)", "source_ids": [d["id"] for d in src]}
        out.append(strategies.build(s, task, docs, summary=summary, packet=packets.get((perturbation, task_id)),
                                    contracts=exp["contracts"], authority=exp.get("authority", "")))
    return out


async def run(svc, exp: dict, *, strategies_: list[str] | None = None, perturbations: list[str] | None = None,
              repeats: int = 1, provider: str | None = None, model: str | None = None, budget_tokens: int = 24000,
              fresh_summary: bool = False, seed: int = 0, only_tasks: list[str] | None = None,
              lab_id: str | None = None, progress=None) -> dict:
    """Run the lab and save it. Returns {"id", "dir", "report"}. A fixed summary is written once per task and
    perturbation and reused across repeats; --fresh-summary writes it again for every repeat (end to end)."""
    from . import report as _report
    p = plan(exp, strategies_, perturbations, repeats, only_tasks)
    lab_id = lab_id or new_id("ctx")
    out = labs_dir(svc.settings) / lab_id
    (out / "trials").mkdir(parents=True, exist_ok=False)
    llm = svc.provider(provider)
    corpora, records = corpora_for(exp, p["tasks"], p["perturbations"])
    texts = {d["id"]: d["text"] for docs in corpora.values() for d in docs}
    config = {"id": lab_id, "kind": "lab", "suite": exp["name"], "title": exp["title"], "suite_sha256": exp["sha256"],
              "strategies": p["strategies"], "perturbations": p["perturbations"], "tasks": [t["id"] for t in p["tasks"]],
              "repeats": p["repeats"], "provider": llm.name, "model": model or llm.cfg.model,
              "budget_tokens": budget_tokens, "summary": "fresh each repeat" if fresh_summary else "fixed",
              "seed": seed, "instructions_sha256": _corpus.digest(strategies.INSTRUCTIONS), "started_at": now()}
    _write(out / "config.json", config)
    _write(out / "perturbations.json", records)
    _write(out / "status.json", {"state": "running", "done": 0, "total": p["trials"]})
    needs_packet = any(strategies.parse(s)[0] == "packet" for s in p["strategies"])
    packets = _packets(svc, corpora, p["tasks"], provider) if needs_packet else {}
    if packets:
        _write(out / "packets.json", {f"{k[0]}|{k[1]}": [d["id"] for d in v] for k, v in packets.items()})

    summaries: dict = {}

    async def summary_for(task: dict, pert: str, kind: str, rep: int) -> dict:
        key = (task["id"], pert, kind, rep if fresh_summary else 0)
        if key in summaries:
            return summaries[key]
        docs = corpora[pert]
        src = docs if kind == "all" else [d for d in docs if d["id"] not in set(task.get("selected", []))]
        if not src:
            summaries[key] = {"text": "Nothing was left out.", "source_ids": [], "tokens_in": 0, "tokens_out": 0,
                              "cost_usd": 0.0, "latency_ms": 0}
            return summaries[key]
        system, user = strategies.summary_request(src)
        if strategies.tokens(system) + strategies.tokens(user) > budget_tokens:
            raise LabError(f"the documents to summarise are over the {budget_tokens}-token budget")
        c = await llm.complete(ChatRequest(messages=[{"role": "user", "content": user}], system=system, model=model or "",
                                           max_tokens=SUMMARY_MAX_TOKENS, temperature=0.0))
        if not c.text.strip():
            raise LabError("the summary came back empty")
        summaries[key] = {"text": c.text.strip(), "source_ids": [d["id"] for d in src], "tokens_in": c.tokens_in,
                          "tokens_out": c.tokens_out, "cost_usd": c.cost_usd, "latency_ms": c.latency_ms}
        return summaries[key]

    trials = [(t, pert, s, r) for t in p["tasks"] for pert in p["perturbations"] for s in p["strategies"]
              for r in range(p["repeats"])]
    random.Random(seed).shuffle(trials)
    results = []
    for n, (task, pert, strat, rep) in enumerate(trials, 1):
        base, _ = strategies.parse(strat)
        rec = {"n": n, "task": task["id"], "perturbation": pert, "strategy": strat, "repeat": rep}
        try:
            summary = None
            if base in ("selected_summary", "summary_only"):
                kind = "omitted" if base == "selected_summary" else "all"
                summary = await summary_for(task, pert, kind, rep)
                rec["summary"] = {"id": f"{task['id']}|{pert}|{kind}|{rep if fresh_summary else 0}",
                                  **{k: summary[k] for k in ("tokens_in", "tokens_out", "cost_usd", "latency_ms")}}
            req = strategies.build(strat, task, corpora[pert], summary=summary, packet=packets.get((pert, task["id"])),
                                   contracts=exp["contracts"], authority=exp.get("authority", ""))
            rec.update({"documents": req["documents"], "summary_sources": req["summary_sources"],
                        "estimated_tokens": req["estimated_tokens"]})
            if req["estimated_tokens"] > budget_tokens:
                rec.update({"status": "infeasible", "why": f"{req['estimated_tokens']} estimated tokens > budget "
                                                           f"{budget_tokens} (never truncated)"})
            else:
                start = time.perf_counter()
                c = await llm.complete(ChatRequest(messages=[{"role": "user", "content": req["user"]}], system=req["system"],
                                                   model=model or "", max_tokens=ANSWER_MAX_TOKENS, temperature=0.0,
                                                   json_mode=True))
                g = grade(c.text, task.get("expected") or {}, texts, req["allowed"])
                rec.update({"status": "malformed" if g["malformed"] else "done", "tokens_in": c.tokens_in,
                            "tokens_out": c.tokens_out, "cost_usd": c.cost_usd,
                            "latency_ms": c.latency_ms or int((time.perf_counter() - start) * 1000), "grade": g})
                _write(out / "trials" / f"{n:04}.json", {**rec, "request": {"system": req["system"], "user": req["user"]},
                                                         "response": c.text})
        except (ProviderError, LabError) as exc:
            rec.update({"status": "error", "error": str(exc)[:400]})
        results.append(rec)
        _write(out / "status.json", {"state": "running", "done": n, "total": len(trials)})
        if progress:
            progress(n, len(trials), rec)
    _write(out / "summaries.json", [{"task": k[0], "perturbation": k[1], "kind": k[2], "repeat": k[3], **v}
                                    for k, v in summaries.items()])
    _write(out / "results.json", results)
    rep = _report.summarize(config, results, list(summaries.values()))
    _write(out / "report.json", rep)
    config["finished_at"] = now()
    _write(out / "config.json", config)
    _write(out / "status.json", {"state": "done", "done": len(trials), "total": len(trials)})
    return {"id": lab_id, "dir": str(out), "report": rep}


def list_labs(settings, limit: int = 30) -> list[dict]:
    base = labs_dir(settings)
    if not base.is_dir():
        return []
    out = []
    for d in sorted(base.glob("ctx_*"), key=lambda x: x.stat().st_mtime, reverse=True)[:limit]:
        try:
            cfg = json.loads((d / "config.json").read_text(encoding="utf-8"))
            status = json.loads((d / "status.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        rep = d / "report.json"
        best = json.loads(rep.read_text(encoding="utf-8")).get("best") if rep.exists() else None
        out.append({"id": cfg["id"], "suite": cfg["suite"], "title": cfg.get("title", cfg["suite"]),
                    "started_at": cfg.get("started_at"), "state": status.get("state"), "done": status.get("done"),
                    "total": status.get("total"), "provider": cfg.get("provider"), "model": cfg.get("model"), "best": best})
    return out


def lab_detail(settings, lab_id: str) -> dict | None:
    if not lab_id.startswith("ctx_") or "/" in lab_id or "\\" in lab_id or ".." in lab_id:
        return None
    d = labs_dir(settings) / lab_id
    if not (d / "config.json").exists():
        return None

    def read(name, default=None):
        f = d / name
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else default
    return {"config": read("config.json"), "status": read("status.json", {}), "report": read("report.json"),
            "results": read("results.json", []), "perturbations": read("perturbations.json", {})}


def trial_detail(settings, lab_id: str, n: int) -> dict | None:
    if lab_detail(settings, lab_id) is None:
        return None
    f = labs_dir(settings) / lab_id / "trials" / f"{int(n):04}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
