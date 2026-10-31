"""Optional background thinking (M41): `[brains] reflect = true` lets one brain think on its own each interval.

Off by default: then brains only react to real events and the nightly sleep. On, each interval the project brain with
the most activity since its last thought gets one call to a **local** model (never cloud, whatever the privacy level)
over its newest documents and memories, and writes one "thought": an insight of kind `thought` in that brain, labelled
as a model's reflection, with the sources it read. At most `daily_cap` a day, and never past the daily budget.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone

from ..providers.base import ChatRequest
from .scope import Filter
from .tree import label

PROMPT = ("You are one brain inside a person's second brain: the folder named below. Read its newest material and "
          "write ONE short thought (2-3 sentences): a connection, a pattern or an open question you notice. Use only "
          "what's in the material. Start with the thought itself, no preamble.")


class ReflectError(RuntimeError):
    pass


def local_provider(svc):
    """The provider for background thinking: [brains] provider or the default model, only if it runs locally."""
    s = svc.settings
    name = (s.brains.provider or s.models.default).split("/", 1)[0]
    cfg = s.providers.get(name)
    if cfg is None or not (cfg.local or cfg.kind in ("ollama", "stub")):
        raise ReflectError(f"background thinking runs on a local model only; {name} isn't one")
    if not s.provider_allowed(name):
        raise ReflectError(f"{name} isn't allowed by the privacy level")
    return svc.provider(name)


def thoughts_today(conn) -> int:
    day = datetime.now(timezone.utc).date().isoformat()
    return conn.execute("SELECT COUNT(*) FROM insights WHERE kind='thought' AND created_at >= ?", (day,)).fetchone()[0]


def busiest(conn) -> str | None:
    """The project brain with the most events since its last thought (ties: the larger)."""
    since = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(timespec="seconds")
    rows = conn.execute("SELECT substr(scope, 1, CASE WHEN instr(substr(scope, 9), '/') > 0 THEN 8 + instr(substr(scope, 9), '/') - 1 "
                        "ELSE length(scope) END) AS brain, COUNT(*) FROM events WHERE scope LIKE 'project:%' AND created_at >= ? "
                        "GROUP BY brain ORDER BY 2 DESC LIMIT 10", (since,)).fetchall()
    for brain, _n in rows:
        last = conn.execute("SELECT MAX(created_at) FROM insights WHERE kind='thought' AND scope=?", (brain,)).fetchone()[0]
        fresh = conn.execute("SELECT COUNT(*) FROM events WHERE (scope = ? OR (scope >= ? AND scope < ?)) AND created_at > ?",
                             (brain, brain + "/", brain + "0", last or "")).fetchone()[0]
        if fresh:
            return brain
    return None


async def think(svc, brain_id: str) -> dict:
    """One thought for one brain. Returns {insight_id, text}. Raises ReflectError when it may not run."""
    from ..memory.loop.consolidate import insight
    llm = local_provider(svc)
    conn = svc.db.conn
    f = Filter(conn, brain_id)
    dw, dp = f.docs()
    docs = conn.execute(f"SELECT d.id, d.title FROM documents d WHERE {dw} AND d.source != 'wiki' ORDER BY d.ingested_at DESC LIMIT 5",
                        dp).fetchall()
    mw, mp = f.memories()
    mems = conn.execute(f"SELECT m.content FROM memories m WHERE m.status='active' AND {mw} ORDER BY m.created_at DESC LIMIT 5",
                        mp).fetchall()
    if not docs and not mems:
        raise ReflectError(f"{label(brain_id)} has nothing to think about yet")
    parts = []
    for doc_id, title in docs:
        first = conn.execute("SELECT text FROM chunks WHERE document_id=? ORDER BY ord LIMIT 1", (doc_id,)).fetchone()
        parts.append(f"## {title}\n{(first[0] if first else '')[:700]}")
    parts += [f"- memory: {m[0][:300]}" for m in mems]
    c = await llm.complete(ChatRequest(system=PROMPT, messages=[{"role": "user", "content": f"Folder: {label(brain_id)}\n\n<material>\n"
                                                                 + "\n\n".join(parts) + "\n</material>"}], max_tokens=180, temperature=0.4))
    text = " ".join(c.text.split())[:600]
    if not text:
        raise ReflectError("the model returned nothing")
    sources = ", ".join(t for _, t in docs[:5])
    body = f"{text}\n\n(A model's reflection, not a fact. Read: {sources or 'its memories'}.)"
    key = f"{brain_id}|{datetime.now(timezone.utc).isoformat(timespec='minutes')}"
    insight(conn, "thought", f"A thought in {label(brain_id)}", body, [], key, scope=brain_id)
    row = conn.execute("SELECT id FROM insights WHERE kind='thought' AND scope=? ORDER BY id DESC LIMIT 1", (brain_id,)).fetchone()
    return {"insight_id": row[0] if row else None, "text": text, "brain": brain_id}


async def reflect_loop(svc) -> None:
    """Background (embedded in the server): idle unless [brains] reflect is on."""
    while True:
        cfg = svc.settings.brains
        await asyncio.sleep(max(5, cfg.reflect_every_min) * 60 if cfg.reflect else 300)
        if not cfg.reflect:
            continue
        try:
            from ..budget import over
            if over(svc) or thoughts_today(svc.db.conn) >= cfg.daily_cap:
                continue
            brain = busiest(svc.db.conn)
            if brain:
                await think(svc, brain)
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 - a missed thought never hurts the server
            continue
