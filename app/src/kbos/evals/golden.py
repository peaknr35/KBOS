"""Golden set: real questions about YOUR library, answered from your real database, scored over time.

The synthetic cases in quality/evals/cases/ prove KBOS's behaviour on tiny fixtures. This proves the claim that
matters to you and to anyone you show KBOS to: "it answers correctly from our own documents". The questions live in
`data/evals/golden.yaml` (private, gitignored: they are about your notes), one entry per question:

    - id: g01
      question: "Why did we switch the dashboard to the brain view?"
      docs: ["M13-kbos-ui"]            # the answer must cite a passage from a document whose title contains one of these
      facts: ["living brain", "regions"]   # and mention these (case-insensitive)
      abstain: false                   # true = the right answer is "I don't know" (it is not in your notes)

Answers run with persist=False and no web: nothing is archived, no memory is written, only your notes are used.
`kbos eval golden draft` proposes starters from your recent documents; rewrite them into real questions."""

from __future__ import annotations

import json
import random
import re
import time
from pathlib import Path

import yaml

from ..storage import new_id, now, rows, tx
from ..storage.atomic import atomic_write_text


CODE_FILE = re.compile(r"\.(py|js|jsx|ts|tsx|sql|json|ya?ml|toml|css|scss|html|sh|ps1|bat|lock|cfg|ini|xml|java|go|rs|rb|php|c|cpp|h)$", re.I)
GENERIC = {"readme", "readme.md", "license", "license.md", "changelog.md", "context.md", "index.md", "todo.md"}


def path(settings) -> Path:
    return settings.data_dir / "evals" / "golden.yaml"


def load(settings) -> list[dict]:
    f = path(settings)
    return list(yaml.safe_load(f.read_text(encoding="utf-8")) or []) if f.exists() else []


def save(settings, cases: list[dict]) -> None:
    f = path(settings)
    f.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(f, yaml.safe_dump(cases, sort_keys=False, allow_unicode=True))


def add(settings, question: str, docs: list[str] | None = None, facts: list[str] | None = None, abstain: bool = False) -> dict:
    cases = load(settings)
    n = max([int(m[1]) for c in cases if (m := re.fullmatch(r"g(\d+)", str(c.get("id", ""))))] or [0]) + 1
    case = {"id": f"g{n:02d}", "question": question.strip(), "docs": docs or [], "facts": facts or [], "abstain": abstain}
    save(settings, [*cases, case])
    return case


def draft(svc, n: int = 25, seed: int | None = None) -> list[dict]:
    """Starter questions from your recent documents, spread over projects. Each names the document it should come
    from; you replace the wording and add the facts a right answer must contain."""
    conn = svc.db.conn
    docs = rows(conn.execute(
        "SELECT id, title, project FROM documents WHERE source NOT IN ('wiki','computer','code') AND collection='main' "
        "AND title != '' ORDER BY ingested_at DESC LIMIT 3000").fetchall())
    docs = [d for d in docs if not CODE_FILE.search(d["title"]) and d["title"].lower() not in GENERIC]
    rng = random.Random(seed)
    rng.shuffle(docs)
    seen, picked = set(), []
    for d in docs:
        key = d["project"] or d["title"]
        if key in seen:
            continue
        heads = [h[0].strip() for h in conn.execute(
            "SELECT heading FROM chunks WHERE document_id=? AND heading != '' ORDER BY ord LIMIT 6", (d["id"],)).fetchall()]
        title = d["title"].lower()
        about = next((a for a in (h.split(" > ")[-1].strip() for h in heads)          # "Doc > Section" → "Section"
                      if a.lower() != title and not a.lower().startswith(title) and not re.search(r"·\s*part\s*\d", a, re.I)
                      and len(a) > 3), "")
        q = f"What does {d['title']} say about {about}?" if about and about.lower() != d["title"].lower() else f"What is {d['title']} about?"
        picked.append({"question": q, "docs": [d["title"]], "facts": [], "abstain": False,
                       "note": "DRAFT: rewrite as a question you would really ask; add facts the answer must contain"})
        seen.add(key)
        if len(picked) >= n:
            break
    return picked


def _grade(case: dict, done: dict) -> list[dict]:
    answer = (done.get("answer") or "").lower()
    cites = done.get("citations") or []
    checks = []
    if case.get("abstain"):
        checks.append({"grader": "abstains", "passed": bool(done.get("abstained")), "detail": "abstained" if done.get("abstained") else "answered"})
        return checks
    checks.append({"grader": "cites", "passed": bool(cites), "detail": f"{len(cites)} citation(s)"})
    if case.get("docs"):
        titles = [str(c.get("title", "")).lower() for c in cites]
        hit = [d for d in case["docs"] if any(d.lower() in t for t in titles)]
        checks.append({"grader": "right_document", "passed": bool(hit),
                       "detail": f"cited {', '.join(t[:40] for t in titles[:3]) or 'nothing'}"})
    for f in case.get("facts") or []:
        checks.append({"grader": f"fact:{f}", "passed": f.lower() in answer, "detail": ""})
    return checks


async def run(svc, provider: str | None = None, only: str | None = None, label: str = "") -> dict:
    from ..knowledge.answer import answer_stream
    cases = [c for c in load(svc.settings) if not only or str(c.get("id")) == only]
    if not cases:
        raise FileNotFoundError(f"no golden questions yet: `kbos eval golden draft` or `kbos eval golden add` ({path(svc.settings)})")
    prov = provider or svc.settings.models.default
    results = []
    for c in cases:
        start = time.perf_counter()
        done: dict = {}
        async for ev in answer_stream(svc, c["question"], provider=provider, use_web=False, persist=False, channel="eval",
                                      notes="always"):
            if ev["type"] in ("done", "error"):
                done = ev
        if done.get("type") == "error":
            checks = [{"grader": "ran", "passed": False, "detail": done.get("message", "")[:200]}]
        else:
            checks = _grade(c, done)
        usage = done.get("usage") or {}
        results.append({"case_id": c["id"], "area": "golden", "passed": all(x["passed"] for x in checks),
                        "score": round(sum(x["passed"] for x in checks) / max(1, len(checks)), 3),
                        "latency_ms": int((time.perf_counter() - start) * 1000),
                        "tokens": (usage.get("tokens_in") or 0) + (usage.get("tokens_out") or 0), "cost_usd": usage.get("cost_usd") or 0.0,
                        "detail": {"checks": checks, "question": c["question"], "output": (done.get("answer") or "")[:500]}})
    summary = {"cases": len(results), "passed": sum(r["passed"] for r in results),
               "pass_rate": round(sum(r["passed"] for r in results) / len(results), 3),
               "tokens": sum(r["tokens"] for r in results), "cost_usd": round(sum(r["cost_usd"] for r in results), 6),
               "avg_latency_ms": int(sum(r["latency_ms"] for r in results) / len(results)),
               "avg_score": round(sum(r["score"] for r in results) / len(results), 3)}
    previous = _previous(svc)
    eval_id = new_id("eval")
    model = svc.settings.providers[prov].model if prov in svc.settings.providers else ""
    with tx(svc.db.conn):
        svc.db.conn.execute("INSERT INTO eval_runs VALUES (?,?,?,?,?,?)", (eval_id, f"golden{':' + label if label else ''}", prov, model,
                                                                           json.dumps(summary), now()))
        for r in results:
            svc.db.conn.execute("INSERT INTO eval_results (id, eval_run_id, case_id, area, passed, score, latency_ms, tokens, "
                                "cost_usd, detail, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                                (new_id("evr"), eval_id, r["case_id"], r["area"], int(r["passed"]), r["score"], r["latency_ms"],
                                 r["tokens"], r["cost_usd"], json.dumps(r["detail"]), now()))
    diff = None
    if previous:
        before = {x["case_id"]: x["passed"] for x in previous["results"]}
        diff = {"against": previous["id"], "pass_rate_delta": round(summary["pass_rate"] - previous["summary"].get("pass_rate", 0), 3),
                "tokens_delta": summary["tokens"] - previous["summary"].get("tokens", 0),
                "fixed": [r["case_id"] for r in results if r["passed"] and before.get(r["case_id"]) is False],
                "regressed": [r["case_id"] for r in results if not r["passed"] and before.get(r["case_id"]) is True]}
    return {"id": eval_id, "label": "golden", "provider": prov, "model": model, "summary": summary, "results": results, "diff": diff}


def _previous(svc) -> dict | None:
    from .runner import eval_detail
    r = svc.db.conn.execute("SELECT id FROM eval_runs WHERE label LIKE 'golden%' ORDER BY created_at DESC LIMIT 1").fetchone()
    return eval_detail(svc, r[0]) if r else None
