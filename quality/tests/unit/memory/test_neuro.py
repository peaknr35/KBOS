"""M10 brain that learns: sleep consolidation, associative + Hebbian recall, neuromodulators."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from kbos.api.app import create_app
from kbos.neuro.modulators import modulators
from kbos.memory.loop.consolidate import consolidate
from kbos.providers.base import Completion


def _seed(m):
    ids = [m.remember(t, kind=k).memory_id for t, k in [
        ("The ledger service stores invoices in Postgres tables", "fact"),
        ("Invoices for the ledger service live in Postgres tables", "fact"),
        ("Ledger invoices exports run nightly from Postgres", "fact"),
        ("I prefer short bullet summaries in reports", "preference"),
        ("The kitchen website uses Cloudflare Pages hosting", "fact"),
    ]]
    return ids


async def test_sleep_wires_tags_writes_insights_and_claims_without_editing(services):
    ids = _seed(services.memory)
    before = {r[0]: r[1] for r in services.db.conn.execute("SELECT id, content FROM memories")}
    s = await consolidate(services, use_llm=False)
    assert s["replayed"] == 5 and s["new_synapses"] >= 2 and s["auto_tagged"] >= 4
    assert s["claims"]["claims_created"] == 1 and s["release"] == 1
    after = {r[0]: r[1] for r in services.db.conn.execute("SELECT id, content FROM memories")}
    assert after == before                                     # content never touched
    tags = services.db.conn.execute("SELECT tags FROM memories WHERE id=?", (ids[0],)).fetchone()[0]
    assert "ledger" in tags or "invoices" in tags
    kinds = {r[0] for r in services.db.conn.execute("SELECT kind FROM insights")}
    assert "link" in kinds
    job = [e["data"] for e in services.events.since("_system") if e["type"] == "job"][-1]
    assert job["name"] == "Sleep" and job["status"] == "done"
    again = await consolidate(services, use_llm=False)          # idempotent: nothing new
    assert again["new_synapses"] == 0 and again["claims"]["unchanged"] == 1


async def test_stale_thread_and_model_synthesis(services):
    m = services.memory
    _seed(m)
    t = m.remember("I need to finish the Acme booking page by next week", kind="thread")
    services.db.conn.execute("UPDATE memories SET created_at='2026-01-01T00:00:00+00:00' WHERE id=?", (t.memory_id,))
    ids = [r[0] for r in services.db.conn.execute("SELECT id FROM memories LIMIT 2")]

    class LLM:
        async def complete(self, req):
            assert "<memories>" in req.messages[0]["content"]
            return Completion(text=json.dumps({"insights": [{"title": "Ledger is central", "body": "Two sentences.", "ids": ids},
                                                            {"title": "Made up", "ids": ["mem_nope"]}]}),
                              provider="fake", model="haiku", tokens_in=500, tokens_out=60, cost_usd=0.0001)
    services.provider = lambda *a, **k: LLM()
    await consolidate(services, use_llm=True)
    rows = {r[0]: r[1] for r in services.db.conn.execute("SELECT kind, title FROM insights")}
    assert "stale" in rows and rows.get("synthesis") == "Ledger is central"   # uncited insight dropped


async def test_associative_and_hebbian_recall(services):
    m = services.memory
    _seed(m)
    await consolidate(services, use_llm=False)
    services.db.conn.execute("UPDATE associations SET weight=0.9")
    text = m.recall("ledger invoices Postgres").text
    assert "ledger" in text.lower()
    a, b = [r[0] for r in services.db.conn.execute("SELECT id FROM memories WHERE kind='fact' LIMIT 2")]
    services.db.conn.execute("DELETE FROM associations")
    m.mark_recalled([a, b])                                        # recalled together: no link (M29)
    assert services.db.conn.execute("SELECT COUNT(*) FROM associations").fetchone()[0] == 0
    m.learn_from_outcome([a, b], good=True)
    m.learn_from_outcome([a, b], good=True)
    w = services.db.conn.execute("SELECT weight FROM associations").fetchone()[0]
    assert abs(w - 0.15) < 1e-6                                   # 0.1 new + 0.05 after a second good outcome


def test_modulators_follow_real_state(services):
    calm = modulators(services.db.conn)
    assert set(calm) == {"da", "ach", "ne", "sht"} and all(0 < v["level"] <= 1 and v["why"] for v in calm.values())
    from kbos.runtime.scheduler import create_run
    run = create_run(services, "research pricing")
    services.db.conn.execute("UPDATE runs SET status='awaiting_input' WHERE id=?", (run["id"] if isinstance(run, dict) else run,))
    busy = modulators(services.db.conn)
    assert busy["ne"]["level"] > calm["ne"]["level"] and busy["sht"]["level"] < calm["sht"]["level"]
    assert "1 waiting on you" in busy["ne"]["why"]


async def test_brain_api_reports_learning_and_sleep_now(services, monkeypatch):
    monkeypatch.delenv("KBOS_API_TOKEN", raising=False)
    _seed(services.memory)
    c = TestClient(create_app(services))
    out = c.post("/api/brain/sleep", params={"use_llm": False}).json()
    assert out["new_synapses"] >= 2
    b = c.get("/api/brain").json()
    assert b["synapses"] >= 2 and b["claims_approved"] == 1 and b["release"] == 1 and "ne" in b["modulators"]
    assert b["last_sleep"]["new_synapses"] == out["new_synapses"]
    lock = services.settings.data_dir / "job.lock"
    import os
    lock.write_text(f"{os.getpid()}\nWiki build\n", encoding="utf-8")
    assert c.post("/api/brain/sleep").status_code == 409            # never fights another job
    lock.unlink()
