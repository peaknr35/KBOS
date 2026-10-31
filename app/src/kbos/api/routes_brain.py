"""The live brain view: a stats snapshot (how big each region is) and one SSE stream of ALL activity
(every run's events + system events like memory writes and imports). The dashboard maps events to brain regions."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Request

from ..storage import rows
from .auth import Caller, caller, personal_only
from .snapshot import snapshot
from .sse import sse, stream

router = APIRouter(prefix="/api", dependencies=[Depends(personal_only)])


@router.get("/brain")
def brain(request: Request, _: Caller = Depends(caller), brain: str | None = None) -> dict:
    """The brain's numbers. `brain=<id>` (M40): the same numbers for one folder's brain (brains/stats.py)."""
    if brain and brain != "all":
        import hashlib

        from ..brains import scope as _scope
        from ..brains.stats import brain_stats as scoped
        if not _scope.valid(brain):
            raise HTTPException(400, "not a brain id (all, project:<name>[/<folder>], client:<name>)")
        name = "brain-" + hashlib.sha1(brain.encode()).hexdigest()[:16]
        return snapshot(request.app, name, lambda svc: scoped(svc, brain)).get(request.app.state.services)
    return snapshot(request.app, "brain", brain_stats).get(request.app.state.services)


@router.get("/brains")
def brains_node(request: Request, _: Caller = Depends(caller), id: str = "all") -> dict:
    """One brain in the brain of brains (M40): its child brains (subfolders) with their sizes, breadcrumbs, activity."""
    from ..brains import scope as _scope
    from ..brains.tree import node
    if not _scope.valid(id):
        raise HTTPException(400, "not a brain id")
    return node(request.app.state.services.db.conn, id)


def _brain_id(id: str) -> str:
    from ..brains import scope as _scope
    if not _scope.valid(id):
        raise HTTPException(400, "not a brain id")
    return id


@router.get("/brains/senses")
def brains_senses(request: Request, _: Caller = Depends(caller), id: str = "all") -> dict:
    """What one brain sees, hears, touches, tastes and smells: its latest real items per sense (M41)."""
    from ..brains.senses import senses
    return senses(request.app.state.services, _brain_id(id))


@router.get("/brains/learning")
def brains_learning(request: Request, _: Caller = Depends(caller), id: str = "all") -> dict:
    """What one brain learned per day over 30 days, and its newest memories (M41)."""
    from ..brains.senses import learning
    return learning(request.app.state.services, _brain_id(id))


@router.get("/brains/nerves")
def brains_nerves(request: Request, _: Caller = Depends(caller), id: str = "all") -> list:
    """Connections between the brains inside one brain: shared vocabulary, wiki pages compiled from both (M41)."""
    from ..brains.nerves import nerves
    return nerves(request.app.state.services, _brain_id(id))


@router.post("/brains/think")
async def brains_think(request: Request, _: Caller = Depends(caller), id: str = "all") -> dict:
    """Let one brain think once now, on a local model (M41). Works whether or not [brains] reflect is on."""
    from ..brains.reflect import ReflectError, think
    if id == "all":
        raise HTTPException(400, "pick one brain (a project or a folder)")
    try:
        return await think(request.app.state.services, _brain_id(id))
    except ReflectError as exc:
        raise HTTPException(409, str(exc)) from None


def brain_stats(svc) -> dict:
    """How big each region is. Whole-table counts: slow on a big library, so /api/brain serves it via snapshot."""
    c = svc.db.conn
    one = lambda q, *p: c.execute(q, p).fetchone()[0]  # noqa: E731
    since = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(timespec="seconds")
    mem_kinds = {r[0]: r[1] for r in c.execute("SELECT kind, COUNT(*) FROM memories WHERE status='active' GROUP BY kind")}
    return {
        "documents": one("SELECT COUNT(*) FROM documents WHERE source != 'wiki'"),
        "wiki_pages": one("SELECT COUNT(*) FROM documents WHERE source = 'wiki'"),
        "passages": one("SELECT COUNT(*) FROM chunks"),
        "memories": sum(mem_kinds.values()),
        "memory_kinds": mem_kinds,
        "memory_links": one("SELECT COUNT(*) FROM memory_sources"),
        "needs_review": one("SELECT COUNT(*) FROM memories WHERE status IN ('proposed','conflict')"),
        "skills": one("SELECT COUNT(*) FROM skills"),
        "conversations": one("SELECT COUNT(*) FROM conversations"),
        "runs": one("SELECT COUNT(*) FROM runs"),
        "cards": one("SELECT COUNT(*) FROM board_tasks"),
        "runs_active": one("SELECT COUNT(*) FROM runs WHERE status IN ('queued','running')"),
        "runs_waiting": one("SELECT COUNT(*) FROM runs WHERE status IN ('awaiting_input','blocked')"),
        "tasks_running": one("SELECT COUNT(*) FROM tasks WHERE status='running'"),
        # worker tasks + background jobs (import, wiki, sync) that ran to the end: the coordination the cerebellum does
        "tasks_done": one("SELECT COUNT(*) FROM tasks WHERE status='done'")
                      + one("SELECT COUNT(DISTINCT json_extract(data,'$.job_id')) FROM events WHERE type='job' AND json_extract(data,'$.status')='done'"),
        "artifacts": one("SELECT COUNT(*) FROM artifacts WHERE kind IN ('report','html')"),
        "calendar_today": one("SELECT COUNT(*) FROM calendar_events WHERE substr(start,1,10)=?", datetime.now().date().isoformat()),
        "tokens_24h": one("SELECT COALESCE(SUM(tokens_used),0) FROM runs WHERE updated_at >= ?", since)
                      + one("SELECT COALESCE(SUM(tokens_in+tokens_out),0) FROM messages WHERE created_at >= ?", since),
        "eval_pass_rate": _last_eval(c),
        "eval_results": one("SELECT COUNT(*) FROM eval_results"),
        # run manifests + the bounded context each chat/wiki answer was given (its ledger rides on the usage event)
        "manifests": one("SELECT COUNT(*) FROM artifacts WHERE kind='manifest'")
                     + one("SELECT COUNT(*) FROM events WHERE type='usage' AND json_extract(data,'$.context') IS NOT NULL"),
        "sources_gathered": one("SELECT COUNT(*) FROM events WHERE type='source'")
                            + one("SELECT COALESCE(SUM(json_extract(data,'$.context.evidence_sent')),0) FROM events WHERE type='usage'"),
        "verifications": one("SELECT COUNT(*) FROM artifacts WHERE kind='verification'"),
        "tool_calls": one("SELECT COUNT(*) FROM events WHERE type='tool'"),
        "messages": one("SELECT COUNT(*) FROM messages"),
        "judge_calls": one("SELECT COUNT(*) FROM events WHERE type='usage' AND json_extract(data,'$.role')='judge'"),
        "judge_active": svc.judge.available,
        **_metabolism(c, since),
        **_learning(c),
        "last_event_id": one("SELECT COALESCE(MAX(id),0) FROM events"),
    }


def _learning(c) -> dict:
    """What the brain has learned (synapses, insights, claims) + the neuromodulators (neuro/modulators.py)."""
    from ..neuro.modulators import modulators
    from ..memory.loop.consolidate import last_sleep
    one = lambda q: c.execute(q).fetchone()[0]  # noqa: E731
    return {
        "synapses": one("SELECT COUNT(*) FROM associations"),
        "strong_synapses": one("SELECT COUNT(*) FROM associations WHERE weight >= 0.5"),
        "insights": one("SELECT COUNT(*) FROM insights WHERE status != 'dismissed'"),
        "insights_new": one("SELECT COUNT(*) FROM insights WHERE status = 'new'"),
        "claims_approved": one("SELECT COUNT(*) FROM claims WHERE status = 'approved'"),
        "claims_review": one("SELECT COUNT(*) FROM claims WHERE status = 'needs_review'"),
        "release": c.execute("SELECT MAX(version) FROM releases WHERE active=1").fetchone()[0],
        "lessons": one("SELECT COUNT(DISTINCT memory_id) FROM memory_sources WHERE source_type='lesson'"),
        "open_threads": one("SELECT COUNT(*) FROM memories WHERE kind='thread' AND status='active'"),
        "modulators": modulators(c),
        "last_sleep": last_sleep(c),
    }


@router.post("/brain/sleep")
async def sleep_now(request: Request, _: Caller = Depends(caller), use_llm: bool | None = None):
    """Run one sleep cycle now (also runs by itself when idle): synapses, tags, insights, claims. Never edits memories."""
    from ..jobs import busy
    from ..memory.loop.consolidate import consolidate
    svc = request.app.state.services
    if busy(svc):
        raise HTTPException(409, "another job is running — sleep waits until it finishes (see Jobs)")
    return await consolidate(svc, use_llm=use_llm)


def _metabolism(c, since: str) -> dict:
    """Model calls in the last 24h: tokens in (context fed) vs out (generated), cost, and evidence tokens never cited."""
    import json
    calls = tin = tout = waste = cached = 0
    cost = saved = 0.0
    for (data,) in c.execute("SELECT data FROM events WHERE created_at >= ? AND type IN ('usage','context')", (since,)):
        d = json.loads(data)
        if "tokens_in" in d:
            calls += 1
            tin += d.get("tokens_in") or 0
            tout += d.get("tokens_out") or 0
            cost += d.get("cost_usd") or 0.0
            cached += d.get("tokens_cached") or 0
            saved += d.get("saved_usd") or 0.0
        waste += (d.get("context") or {}).get("evidence_unused_tokens") or d.get("evidence_unused_tokens") or 0
    return {"model_calls_24h": calls, "tokens_in_24h": tin, "tokens_out_24h": tout, "cost_24h": round(cost, 6), "context_waste_24h": waste,
            "cached_24h": cached, "saved_24h": round(saved, 6)}


def _last_eval(c) -> float | None:
    import json
    r = c.execute("SELECT summary FROM eval_runs ORDER BY created_at DESC LIMIT 1").fetchone()
    return json.loads(r[0]).get("pass_rate") if r else None


# One lit neuron = one stored item. Each region lists its items in a fixed order; neuron k of `of` lit neurons shows
# item floor(k * total / of), so when a region holds more items than it has neurons the dots still span all of them.
DAY = "(SELECT datetime('now','-1 day'))"
REGION_ITEMS: dict[str, list[tuple[str, str]]] = {
    "temporal": [("doc", "SELECT id FROM documents ORDER BY (source='wiki') DESC, ingested_at DESC, id")],
    "hippocampus": [("memory", "SELECT id FROM memories WHERE status='active' ORDER BY created_at DESC, id")],
    "occipital": [("conversation", "SELECT id FROM conversations ORDER BY updated_at DESC, id"),
                  ("doc", "SELECT id FROM documents WHERE source != 'wiki' ORDER BY ingested_at DESC, id")],
    "prefrontal": [("run", "SELECT id FROM runs ORDER BY created_at DESC, id"),
                   ("card", "SELECT id FROM board_tasks ORDER BY updated_at DESC, id")],
    "parietal": [("event", "SELECT id FROM events WHERE type='source' ORDER BY id DESC")],
    "broca": [("message", "SELECT id FROM messages WHERE role='assistant' ORDER BY created_at DESC, id"),
              ("artifact", "SELECT id FROM artifacts WHERE kind IN ('report','html') ORDER BY created_at DESC, id")],
    "cingulate": [("artifact", "SELECT id FROM artifacts WHERE kind='verification' ORDER BY created_at DESC, id"),
                  ("eval", "SELECT id FROM eval_results ORDER BY rowid DESC")],
    "motor": [("event", "SELECT id FROM events WHERE type='tool' ORDER BY id DESC")],
    "cerebellum": [("task", "SELECT id FROM tasks WHERE status='done' ORDER BY created_at DESC, id")],
    "thalamus": [("artifact", "SELECT id FROM artifacts WHERE kind='manifest' ORDER BY created_at DESC, id")],
    "brainstem": [("event", "SELECT id FROM events WHERE type='usage' AND replace(substr(created_at,1,19),'T',' ') >= "
                            f"{DAY} ORDER BY id DESC")],
    "basal_ganglia": [("event", "SELECT id FROM events WHERE type='usage' AND json_extract(data,'$.role')='judge' ORDER BY id DESC")],
}


def scoped_items(conn, brain_id: str) -> dict[str, list[tuple[str, str, list]]]:
    """REGION_ITEMS for one folder's brain (M40): the same regions and kinds, limited to what is that brain's own."""
    from ..brains.scope import Filter
    f = Filter(conn, brain_id)
    if f.root:
        return {k: [(kind, q, []) for kind, q in v] for k, v in REGION_ITEMS.items()}
    dw, dp = f.docs()
    ew, ep = f.events()
    mw, mp = f.memories()
    rw, rp = f.runs()
    bw, bp = f.cards()
    runs = f"(SELECT r.id FROM runs r WHERE {rw})"
    convs = (f"(SELECT DISTINCT json_extract(e.data,'$.conversation_id') FROM events e WHERE e.type='usage' "
             f"AND json_extract(e.data,'$.persona')='chat' AND {ew})")
    return {
        "temporal": [("doc", f"SELECT d.id FROM documents d WHERE {dw} ORDER BY (d.source='wiki') DESC, d.ingested_at DESC, d.id", dp)],
        "hippocampus": [("memory", f"SELECT m.id FROM memories m WHERE m.status='active' AND {mw} ORDER BY m.created_at DESC, m.id", mp)],
        "occipital": [("conversation", f"SELECT id FROM conversations WHERE id IN {convs} ORDER BY updated_at DESC, id", ep),
                      ("doc", f"SELECT d.id FROM documents d WHERE {dw} AND d.source != 'wiki' ORDER BY d.ingested_at DESC, d.id", dp)],
        "prefrontal": [("run", f"SELECT r.id FROM runs r WHERE {rw} ORDER BY r.created_at DESC, r.id", rp),
                       ("card", f"SELECT b.id FROM board_tasks b WHERE {bw} ORDER BY b.updated_at DESC, b.id", bp)],
        "parietal": [("event", f"SELECT e.id FROM events e WHERE e.type='source' AND {ew} ORDER BY e.id DESC", ep)],
        "broca": [("message", f"SELECT id FROM messages WHERE role='assistant' AND conversation_id IN {convs} ORDER BY created_at DESC, id", ep),
                  ("artifact", f"SELECT id FROM artifacts WHERE kind IN ('report','html') AND run_id IN {runs} ORDER BY created_at DESC, id", rp)],
        "cingulate": [("artifact", f"SELECT id FROM artifacts WHERE kind='verification' AND run_id IN {runs} ORDER BY created_at DESC, id", rp)],
        "motor": [("event", f"SELECT e.id FROM events e WHERE e.type='tool' AND {ew} ORDER BY e.id DESC", ep)],
        "cerebellum": [("task", f"SELECT id FROM tasks WHERE status='done' AND run_id IN {runs} ORDER BY created_at DESC, id", rp)],
        "thalamus": [("artifact", f"SELECT id FROM artifacts WHERE kind='manifest' AND run_id IN {runs} ORDER BY created_at DESC, id", rp)],
        "brainstem": [("event", f"SELECT e.id FROM events e WHERE e.type='usage' AND replace(substr(e.created_at,1,19),'T',' ') >= "
                                f"{DAY} AND {ew} ORDER BY e.id DESC", ep)],
        "basal_ganglia": [("event", f"SELECT e.id FROM events e WHERE e.type='usage' AND json_extract(e.data,'$.role')='judge' AND {ew} "
                                    "ORDER BY e.id DESC", ep)],
    }


@router.get("/brain/item")
def brain_item(region: str, n: int, request: Request, _: Caller = Depends(caller), of: int = 0, brain: str = "all"):
    """What a clicked neuron stands for: neuron `n` of `of` lit neurons in `region` (of one folder's brain, M40)."""
    from ..brains.scope import valid
    svc = request.app.state.services
    c = svc.db.conn
    if not valid(brain):
        raise HTTPException(400, "not a brain id")
    lists = scoped_items(c, brain).get(region)
    if lists is None:
        raise HTTPException(404, "unknown region")
    # Counting needs no order: dropping ORDER BY gives the same number without sorting the whole list (267k documents).
    sizes = [c.execute(f"SELECT COUNT(*) FROM ({q.split(' ORDER BY ')[0]})", p).fetchone()[0] for _, q, p in lists]
    total = sum(sizes)
    if total == 0 or n < 0:
        raise HTTPException(404, "nothing stored here yet")
    k = min(total - 1, (n * total) // of if of > n else n)
    for (kind, q, p), size in zip(lists, sizes, strict=False):
        if k < size:
            item_id = c.execute(f"{q} LIMIT 1 OFFSET ?", (*p, k)).fetchone()[0]
            return {"region": region, "index": k, "total": total, **_item(svc, kind, item_id)}
        k -= size
    raise HTTPException(404, "nothing stored here yet")


@router.get("/jobs")
def jobs(request: Request, _: Caller = Depends(caller), hours: int = 24):
    """Background jobs (imports, sync, labelling, wiki builds): running ones first, with progress and ETA."""
    from ..jobs import current_jobs
    return current_jobs(request.app.state.services.db.conn, min(hours, 24 * 7))


@router.get("/jobs/log")
def jobs_log(request: Request, _: Caller = Depends(caller), n: int = 150):
    """Job milestones (start, waiting, folder/page done, finished) — not the progress ticks — newest first."""
    rows = request.app.state.services.db.conn.execute(
        """SELECT id, message, data, created_at FROM events WHERE type='job'
           AND (json_extract(data,'$.status') != 'progress' OR json_extract(data,'$.detail') != '') ORDER BY id DESC LIMIT ?""",
        (min(n, 500),)).fetchall()
    return [{"id": r[0], "text": r[1], "at": r[3], "status": json.loads(r[2]).get("status", ""), "job": json.loads(r[2]).get("name", "")}
            for r in rows]


@router.get("/brain/doc/{doc_id}")
def brain_doc(doc_id: str, request: Request, _: Caller = Depends(caller)):
    """One document for the reader (e.g. a wiki page's source)."""
    svc = request.app.state.services
    if not svc.db.conn.execute("SELECT 1 FROM documents WHERE id=?", (doc_id,)).fetchone():
        raise HTTPException(404, "no such document")
    return _item(svc, "doc", doc_id)


def _item(svc, kind: str, item_id) -> dict:
    c = svc.db.conn
    if kind == "doc":
        d = c.execute("SELECT id, source, source_id, title, location, collection, project, ts, ingested_at FROM documents WHERE id=?", (item_id,)).fetchone()
        if d["source"] == "wiki":
            return {"kind": "wiki", "id": d["id"], "title": d["title"], "ref": d["source_id"]}
        parts = [(f"## {h}\n\n" if h else "") + t for h, t in c.execute("SELECT heading, text FROM chunks WHERE document_id=? ORDER BY id", (d["id"],))]
        body = "\n\n".join(parts)
        page = svc.wiki.for_document(d["id"], wait=False)   # never hold up the reader for the page map
        return {"kind": "doc", "id": d["id"], "title": d["title"], "body": body[:40_000] + ("\n\n…" if len(body) > 40_000 else ""),
                "meta": {"project": d["project"], "collection": d["collection"], "type": d["source"], "modified": d["ts"][:10],
                         "location": d["location"],
                         "imported": d["ingested_at"][:10], "passages": len(parts)},
                "wiki_page": page["title"] if page else None}
    if kind == "memory":
        m = c.execute("SELECT * FROM memories WHERE id=?", (item_id,)).fetchone()
        srcs = c.execute("SELECT source_type, source_id, excerpt FROM memory_sources WHERE memory_id=?", (item_id,)).fetchall()
        prov = "\n".join(f"- {s['source_type']}: {s['excerpt'] or s['source_id']}" for s in srcs)
        return {"kind": "memory", "id": m["id"], "title": f"{m['kind'].capitalize()} memory",
                "body": m["content"] + (f"\n\n## Provenance\n{prov}" if prov else ""),
                "meta": {"status": m["status"], "confidence": m["confidence"], "pinned": bool(m["pinned"]), "created": m["created_at"][:10]}}
    if kind == "conversation":
        cv = c.execute("SELECT * FROM conversations WHERE id=?", (item_id,)).fetchone()
        msgs = c.execute("SELECT role, content FROM messages WHERE conversation_id=? ORDER BY created_at LIMIT 40", (item_id,)).fetchall()
        body = "\n\n".join(f"**{'You' if r['role'] == 'user' else 'KBOS'}:** {r['content']}" for r in msgs)
        return {"kind": "conversation", "id": cv["id"], "title": cv["title"] or "Conversation", "body": body,
                "meta": {"channel": cv["channel"], "messages": len(msgs), "updated": cv["updated_at"][:10]}}
    if kind == "run":
        r = c.execute("SELECT * FROM runs WHERE id=?", (item_id,)).fetchone()
        return {"kind": "run", "id": r["id"], "title": r["goal"][:120], "body": r["spec"] or r["goal"],
                "meta": {"status": r["status"], "stage": r["stage"], "persona": r["persona"], "created": r["created_at"][:10]}}
    if kind == "message":
        r = c.execute("SELECT m.*, c.title AS conv FROM messages m JOIN conversations c ON c.id = m.conversation_id WHERE m.id=?", (item_id,)).fetchone()
        q = c.execute("SELECT content FROM messages WHERE conversation_id=? AND role='user' AND created_at <= ? ORDER BY created_at DESC LIMIT 1",
                      (r["conversation_id"], r["created_at"])).fetchone()
        cites = json.loads(r["citations"] or "[]")
        return {"kind": "answer", "id": r["id"], "title": (q[0] if q else r["conv"] or "Answer")[:140], "body": r["content"],
                "question": q[0] if q else "", "citations": cites,
                "meta": {"model": f"{r['provider'] or ''} {r['model'] or ''}".strip(), "sources": len(cites), "date": r["created_at"][:10]}}
    if kind == "artifact":
        a = c.execute("SELECT * FROM artifacts WHERE id=?", (item_id,)).fetchone()
        body = ""
        f = svc.settings.data_dir / a["path"]
        if f.exists() and f.stat().st_size < 200_000 and a["mime"] != "text/html":
            text = f.read_text(encoding="utf-8", errors="replace")
            body = f"```json\n{text[:20000]}\n```" if a["mime"] == "application/json" else text
        return {"kind": "artifact", "id": a["id"], "title": a["title"] or a["kind"], "body": body or f"({a['kind']} artifact: {a['path']})",
                "meta": {"kind": a["kind"], "run": a["run_id"] or "", "created": a["created_at"][:10]}}
    if kind == "task":
        t = c.execute("SELECT * FROM tasks WHERE id=?", (item_id,)).fetchone()
        return {"kind": "task", "id": t["id"], "title": t["title"], "body": t["error"] or t["answer"] or t["input"],
                "meta": {"role": t["role"], "status": t["status"], "attempts": t["attempt"], "run": t["run_id"]}}
    if kind == "card":
        b = svc.board.get(item_id)
        thread = "\n".join(f"- {x['author'] or 'kbos'} ({x['kind']}): {x['body'][:300]}" for x in b["comments"][-8:])
        return {"kind": "card", "id": b["id"], "title": b["title"], "body": (b["brief"] or "") + (f"\n\n## Thread\n{thread}" if thread else ""),
                "meta": {"status": b["status"], "assignee": b["assignee"] or "", "deliverable": b["deliverable"], "run": b["run_id"] or "",
                         "project": b["project"]}}
    if kind == "eval":
        e = c.execute("SELECT * FROM eval_results WHERE id=?", (item_id,)).fetchone()
        return {"kind": "eval", "id": e["id"], "title": f"Eval {e['case_id']}", "body": f"Area: {e['area']}\n\nScore: {e['score']}",
                "meta": {"passed": bool(e["passed"]), "latency_ms": e["latency_ms"], "tokens": e["tokens"]}}
    ev = c.execute("SELECT * FROM events WHERE id=?", (item_id,)).fetchone()
    data = json.loads(ev["data"] or "{}")
    return {"kind": "event", "id": ev["id"], "title": ev["message"][:160] or ev["type"],
            "body": f"```json\n{json.dumps(data, indent=2, default=str)[:20000]}\n```",
            "meta": {"type": ev["type"], "run": ev["run_id"], "when": ev["created_at"][:19].replace("T", " ")}}


@router.get("/activity")
async def activity(request: Request, _: Caller = Depends(caller), last_event_id: str | None = Header(default=None), after: int | None = None,
                   brain: str | None = None):
    """SSE of every event as it happens. Starts from now (or Last-Event-ID / ?after= to replay).
    `brain=<id>` (M40): only that brain's events and its child brains' (a parent hears everything below it)."""
    from ..brains.scope import valid
    conn = request.app.state.services.db.conn
    if brain and not valid(brain):
        raise HTTPException(400, "not a brain id")
    only = None if not brain or brain == "all" else brain

    def mine(ev: dict) -> bool:
        s = ev.get("scope")
        return only is None or bool(s and (s == only or s.startswith(only + "/")))
    if (last_event_id or "").isdigit():
        start = int(last_event_id)
    elif after is not None:
        start = after
    else:
        start = conn.execute("SELECT COALESCE(MAX(id),0) FROM events").fetchone()[0]

    async def gen():
        last, idle = start, 0
        while not await request.is_disconnected():
            batch = rows(conn.execute("SELECT * FROM events WHERE id > ? ORDER BY id LIMIT 200", (last,)).fetchall(), ("data",))
            for ev in batch:
                last = ev["id"]
                if mine(ev):
                    yield sse(ev["type"], ev, id=ev["id"])
            idle = 0 if batch else idle + 1
            if idle and idle % 30 == 0:
                yield ": keep-alive\n\n"
            await asyncio.sleep(0.4)
    return stream(gen())
