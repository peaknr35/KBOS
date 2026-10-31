"""/api/brain's numbers for one brain (M40). The same fields with the same meaning at every level, down to a T.

The root returns exactly what `/api/brain` always returned. A folder's brain counts what is really its own:

    Knowledge (temporal)     its documents and passages, and wiki pages compiled from them
    Memory (hippocampus)     memories saved in its scope
    Input (occipital)        its documents, plus conversations its answers came from
    Director (prefrontal)    runs for its scope (or with events in it), and its board cards
    Researchers (parietal)   sources gathered in its events, evidence its answers were given
    Writer (broca)           its answers and its runs' reports
    Verifier (cingulate)     its runs' verifications (evals belong to the whole brain)
    Tools (motor)            tool calls in its events
    Workers (cerebellum)     its runs' finished tasks and its finished jobs
    Context compiler         its runs' manifests and the context its answers were given
    Models (brainstem)       model calls, tokens and cost in its events, last 24 h
    Judge (basal ganglia)    judge calls in its events
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from . import ROOT
from .scope import Filter


def brain_stats(svc, brain_id: str = ROOT) -> dict:
    f = Filter(svc.db.conn, brain_id)
    if f.root:
        from ..api.routes_brain import brain_stats as whole
        return {**whole(svc), "brain": ROOT}
    c = svc.db.conn
    since = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(timespec="seconds")
    dw, dp = f.docs()
    ew, ep = f.events()
    mw, mp = f.memories()
    rw, rp = f.runs()
    bw, bp = f.cards()

    def one(sql: str, *params) -> int:
        try:
            return c.execute(sql, params).fetchone()[0] or 0
        except Exception:  # noqa: BLE001 - a table from a later migration: nothing counted yet
            return 0

    runs_sub = f"SELECT r.id FROM runs r WHERE {rw}"
    docs_sub = f"SELECT d.id FROM documents d WHERE {dw} AND d.source != 'wiki'"
    mem_kinds = {}
    try:
        mem_kinds = {r[0]: r[1] for r in c.execute(f"SELECT m.kind, COUNT(*) FROM memories m WHERE m.status='active' AND {mw} GROUP BY m.kind", mp)}
    except Exception:  # noqa: BLE001
        pass
    answers = one(f"SELECT COUNT(*) FROM events e WHERE e.type='usage' AND json_extract(e.data,'$.persona')='chat' AND {ew}", *ep)
    conversations = one(f"SELECT COUNT(DISTINCT json_extract(e.data,'$.conversation_id')) FROM events e WHERE e.type='usage' "
                        f"AND json_extract(e.data,'$.persona')='chat' AND {ew}", *ep)
    metab = _metabolism(c, since, ew, ep)
    out = {
        "brain": f.id,
        "documents": one(f"SELECT COUNT(*) FROM documents d WHERE {dw} AND d.source != 'wiki'", *dp),
        "wiki_pages": _wiki_pages(c, docs_sub, dp),
        "passages": one(f"SELECT COUNT(*) FROM chunks WHERE document_id IN ({docs_sub})", *dp),
        "memories": sum(mem_kinds.values()),
        "memory_kinds": mem_kinds,
        "memory_links": 0,
        "needs_review": one(f"SELECT COUNT(*) FROM memories m WHERE m.status IN ('proposed','conflict') AND {mw}", *mp),
        "skills": 0,
        "conversations": conversations,
        "messages": answers * 2,                    # broca reads messages / 2: one question + one answer each
        "runs": one(f"SELECT COUNT(*) FROM runs r WHERE {rw}", *rp),
        "cards": one(f"SELECT COUNT(*) FROM board_tasks b WHERE {bw}", *bp),
        "runs_active": one(f"SELECT COUNT(*) FROM runs r WHERE r.status IN ('queued','running') AND {rw}", *rp),
        "runs_waiting": one(f"SELECT COUNT(*) FROM runs r WHERE r.status IN ('awaiting_input','blocked') AND {rw}", *rp),
        "tasks_running": one(f"SELECT COUNT(*) FROM tasks WHERE status='running' AND run_id IN ({runs_sub})", *rp),
        "tasks_done": one(f"SELECT COUNT(*) FROM tasks WHERE status='done' AND run_id IN ({runs_sub})", *rp)
                      + one(f"SELECT COUNT(DISTINCT json_extract(e.data,'$.job_id')) FROM events e WHERE e.type='job' "
                            f"AND json_extract(e.data,'$.status')='done' AND {ew}", *ep),
        "artifacts": one(f"SELECT COUNT(*) FROM artifacts WHERE kind IN ('report','html') AND run_id IN ({runs_sub})", *rp),
        "calendar_today": 0,
        "tokens_24h": metab["tokens_in_24h"] + metab["tokens_out_24h"],
        "eval_pass_rate": None,
        "eval_results": 0,                          # evals test the whole brain, not one folder
        "manifests": one(f"SELECT COUNT(*) FROM artifacts WHERE kind='manifest' AND run_id IN ({runs_sub})", *rp)
                     + one(f"SELECT COUNT(*) FROM events e WHERE e.type='usage' AND json_extract(e.data,'$.context') IS NOT NULL AND {ew}", *ep),
        "sources_gathered": one(f"SELECT COUNT(*) FROM events e WHERE e.type='source' AND {ew}", *ep)
                            + one(f"SELECT COALESCE(SUM(json_extract(e.data,'$.context.evidence_sent')),0) FROM events e "
                                  f"WHERE e.type='usage' AND {ew}", *ep),
        "verifications": one(f"SELECT COUNT(*) FROM artifacts WHERE kind='verification' AND run_id IN ({runs_sub})", *rp),
        "tool_calls": one(f"SELECT COUNT(*) FROM events e WHERE e.type='tool' AND {ew}", *ep),
        "judge_calls": one(f"SELECT COUNT(*) FROM events e WHERE e.type='usage' AND json_extract(e.data,'$.role')='judge' AND {ew}", *ep),
        "judge_active": svc.judge.available,
        **metab,
        "insights": one("SELECT COUNT(*) FROM insights WHERE status != 'dismissed' AND (scope = ? OR (scope >= ? AND scope < ?))",
                        f.id, f.id + "/", f.id + "0"),
        "insights_new": one("SELECT COUNT(*) FROM insights WHERE status = 'new' AND (scope = ? OR (scope >= ? AND scope < ?))",
                            f.id, f.id + "/", f.id + "0"),
        "work_records": _work(c, f),
        "last_event_id": one("SELECT COALESCE(MAX(id),0) FROM events"),
    }
    return out


def _wiki_pages(c, docs_sub: str, dp: list) -> int:
    """Wiki pages compiled from this brain's documents (their metadata's derived_from)."""
    try:
        ids = {r[0] for r in c.execute(docs_sub, dp)}
        if not ids:
            return 0
        n = 0
        for (meta,) in c.execute("SELECT metadata FROM documents WHERE source='wiki'"):
            src = (json.loads(meta or "{}") or {}).get("derived_from") or []
            if any(s in ids for s in src):
                n += 1
        return n
    except Exception:  # noqa: BLE001
        return 0


def _work(c, f) -> int:
    try:
        return c.execute("SELECT COUNT(*) FROM work_records WHERE scope = ? OR (scope >= ? AND scope < ?)",
                         (f.id, f.id + "/", f.id + "0")).fetchone()[0]
    except Exception:  # noqa: BLE001 - before migration 0023
        return 0


def _metabolism(c, since: str, ew: str, ep: list) -> dict:
    calls = tin = tout = waste = cached = 0
    cost = saved = 0.0
    for (data,) in c.execute(f"SELECT e.data FROM events e WHERE e.created_at >= ? AND e.type IN ('usage','context') AND {ew}",
                             (since, *ep)):
        d = json.loads(data)
        if "tokens_in" in d:
            calls += 1
            tin += d.get("tokens_in") or 0
            tout += d.get("tokens_out") or 0
            cost += d.get("cost_usd") or 0.0
            cached += d.get("tokens_cached") or 0
            saved += d.get("saved_usd") or 0.0
        waste += (d.get("context") or {}).get("evidence_unused_tokens") or d.get("evidence_unused_tokens") or 0
    return {"model_calls_24h": calls, "tokens_in_24h": tin, "tokens_out_24h": tout, "cost_24h": round(cost, 6),
            "context_waste_24h": waste, "cached_24h": cached, "saved_24h": round(saved, 6)}
