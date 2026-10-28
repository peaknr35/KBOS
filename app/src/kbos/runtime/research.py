"""Stateless deep research: POST /api/research/stream. Same roles and turn loop as the worker, run in-process,
nothing persisted (public BYOK mode, Cloud Run). Streams: planning → researching → writing → verifying → final_report."""

from __future__ import annotations

import asyncio
import time
from typing import AsyncIterator

from ..providers import ProviderError
from .ctx import NeedsInput, TaskCtx
from .personas import get_persona
from .roles import merge_evidence, run_director, run_researcher, run_verifier, run_writer
from .schemas import parse_spec


async def research_stream(svc, question: str, *, provider: str | None = None, byok_key: str | None = None,
                          persona: str | None = None, budget_tokens: int = 60000, spec_md: str = "") -> AsyncIterator[dict]:
    queue: asyncio.Queue = asyncio.Queue()
    run = {"id": None, "goal": question, "budget_tokens": budget_tokens}
    started = time.perf_counter()
    totals = {"tokens": 0, "cost_usd": 0.0}

    def sink(ev: dict) -> None:
        if ev["type"] == "usage":
            totals["tokens"] += ev["data"].get("tokens", 0)
            totals["cost_usd"] += ev["data"].get("cost_usd") or 0.0
        queue.put_nowait(ev)

    def ctx(role: str, inp: dict, pname: str | None = None) -> TaskCtx:
        c = TaskCtx(svc=svc, run=run, task={"id": None, "role": role, "input": inp}, persona=get_persona(pname, role),
                    provider_name=provider, byok_key=byok_key, ephemeral=True, on_event=sink)
        c.tokens_used = totals["tokens"]
        return c

    def stage(name: str, message: str) -> None:
        queue.put_nowait({"type": "stage", "stage": name, "message": message, "data": {}})

    async def pipeline() -> None:
        try:
            stage("planning", "Planning the research")
            d = ({"spec": parse_spec(spec_md), "spec_md": spec_md} if spec_md     # a ready spec skips the director
                 else await run_director(ctx("director", {"goal": question})))
            queue.put_nowait({"type": "spec", "stage": "planning", "message": "Plan ready", "data": d})

            stage("researching", f"Researching {len(d['spec']['questions'])} question(s)")
            sem = asyncio.Semaphore(svc.settings.runtime.max_parallel_tasks)

            async def one(q: str) -> dict:
                async with sem:
                    return await run_researcher(ctx("researcher", {"question": q, "spec_md": d["spec_md"]}, persona))
            outs = await asyncio.gather(*(one(q) for q in d["spec"]["questions"][:4]))
            items, findings = merge_evidence(outs)

            stage("writing", f"Writing the report from {len(items)} sources")
            wctx = ctx("writer", {"spec_md": d["spec_md"], "evidence_items": items, "findings": findings})
            report = await run_writer(wctx)

            stage("verifying", "Checking citations and requirements")
            v = await run_verifier(ctx("verifier", {"spec_md": d["spec_md"], "evidence_items": items, "report_md": report["markdown"]}))
            if not v["passed"] and svc.settings.runtime.max_repairs > 0:
                stage("writing", "Fixing issues found by the verifier")
                report = await run_writer(ctx("writer", {"spec_md": d["spec_md"], "evidence_items": items, "findings": findings,
                                                         "issues": v["issues"]}))
                v = await run_verifier(ctx("verifier", {"spec_md": d["spec_md"], "evidence_items": items, "report_md": report["markdown"]}))

            html = [a for a in wctx.kept_artifacts if a["kind"] == "html"]
            queue.put_nowait({"type": "final_report", "stage": "final_report", "message": "Final report ready", "data": {
                "title": report["title"], "markdown": report["markdown"], "sources": items, "verification": v,
                "html": html[-1]["content"] if html else None}})
        except NeedsInput as q:
            queue.put_nowait({"type": "error", "message": f"The researcher needs input this stateless endpoint can't take: {q.question}", "data": {}})
        except ProviderError as exc:
            queue.put_nowait({"type": "error", "message": str(exc), "data": {}})
        except Exception as exc:  # noqa: BLE001
            queue.put_nowait({"type": "error", "message": f"research failed: {exc}", "data": {}})
        finally:
            queue.put_nowait(None)

    job = asyncio.create_task(pipeline())
    try:
        while True:
            ev = await queue.get()
            if ev is None:
                break
            yield ev
        yield {"type": "done", "message": "done", "data": {"elapsed_ms": int((time.perf_counter() - started) * 1000), **totals}}
    finally:
        if not job.done():
            job.cancel()  # client disconnected — stateless runs stop (durable runs never do)
