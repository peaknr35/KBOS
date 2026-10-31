"""M23: the model router (easy → cheap model) and the answer cache (same question, nothing changed → instant, $0)."""

from __future__ import annotations

import asyncio

from kbos.config import ProviderCfg
from kbos.knowledge import cache
from kbos.knowledge.answer import answer_stream
from kbos.knowledge.router import route
from kbos.services import Services
from tests.conftest import make_settings


def _svc(tmp_path, **ov):
    s = make_settings(tmp_path, **ov)
    s.providers["cheap"] = ProviderCfg(kind="stub", model="stub-cheap", local=True)
    return Services(s, db_path=tmp_path / "k.sqlite")


def _ask(svc, q, **kw) -> dict:
    async def go():
        done = {}
        async for ev in answer_stream(svc, q, **kw):
            if ev["type"] in ("done", "error"):
                done = ev
        return done
    return asyncio.run(go())


def test_router_rules(tmp_path):
    s = make_settings(tmp_path, models={"cheap": "anthropic/claude-haiku-5-5", "router": "auto"})
    easy = route(s, "Which database did we pick for Atlas?", evidence_strong=True, has_history=False, explicit=False)
    assert easy.cheap and easy.provider == "anthropic" and easy.model == "claude-haiku-5-5"
    for q, kw in [("Why did we pick Postgres over MySQL?", {}), ("Compare the two plans", {}),
                  ("Which database?", {"has_history": True}), ("Which database?", {"evidence_strong": False}),
                  ("Which database?", {"explicit": True}), ("x" * 300, {})]:
        args = {"evidence_strong": True, "has_history": False, "explicit": False, **kw}
        assert not route(s, q, **args).cheap, q
    s.models.router = "off"
    assert not route(s, "Which database did we pick?", evidence_strong=True, has_history=False, explicit=False).cheap


def test_easy_question_uses_cheap_model_and_ledger_says_why(tmp_path):
    svc = _svc(tmp_path, models={"cheap": "cheap/stub-cheap", "router": "auto"})
    svc.knowledge.ingest_text("Atlas", "# Atlas\n\nIn March we chose Postgres 16 for the Atlas ledger because of row-level security.")
    done = _ask(svc, "Which database did we choose for the Atlas ledger?")
    assert done["context"]["route"]["cheap"] is True, done["context"]["route"]   # strong evidence → cheap model
    assert done["usage"]["model"] == "stub-cheap"
    hard = _ask(svc, "Why did we choose Postgres for the Atlas ledger, and should we change it?")
    assert hard["context"]["route"]["cheap"] is False and "reasoning" in hard["context"]["route"]["reason"]


def test_cache_hit_then_miss_after_ingest(tmp_path):
    svc = _svc(tmp_path)
    svc.knowledge.ingest_text("Atlas", "# Atlas\n\nIn March we chose Postgres 16 for the Atlas ledger because of row-level security.")
    q = "Which database did we choose for the Atlas ledger?"
    first = _ask(svc, q)
    assert first["citations"] and first["cached"] is False
    again = _ask(svc, q + "  ")                          # normalized: same question
    assert again["cached"] is True and again["answer"] == first["answer"] and again["usage"]["tokens_in"] == 0
    svc.knowledge.ingest_text("Atlas v2", "# Atlas update\n\nWe moved the Atlas ledger to Postgres 17 in June.")
    after = _ask(svc, q)
    assert after["cached"] is False                      # library changed → the old entry no longer matches
    st = cache.stats(svc.db.conn)
    assert st["cache_hits"] == 1 and st["questions"] == 3


def test_no_cache_for_abstained_or_followups_or_ttl_zero(tmp_path):
    svc = _svc(tmp_path)
    q = "What is the airspeed of an unladen swallow?"
    first_try = _ask(svc, q)
    assert first_try["mode"] == "learn" and not first_try["citations"]   # not in your notes: a general answer (M47 intent)
    assert _ask(svc, q)["cached"] is False               # nothing cited → nothing stored
    svc.knowledge.ingest_text("Atlas", "# Atlas\n\nWe chose Postgres 16 for the Atlas ledger.")
    first = _ask(svc, "Which database for the Atlas ledger?")
    follow = _ask(svc, "Which database for the Atlas ledger?", conversation_id=first["conversation_id"])
    assert follow["cached"] is False                     # a conversation is never answered from the cache
    svc.settings.cache.answers_ttl_s = 0
    assert _ask(svc, "Which database for the Atlas ledger?")["cached"] is False
    assert cache.clear(svc.db.conn) >= 1
