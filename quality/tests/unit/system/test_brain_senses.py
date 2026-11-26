"""Senses, nerves, learning and background thinking (M41): each sense is a real item or "nothing yet", nerves count
shared vocabulary and wiki pages, insights land in their brain, and thinking is off by default, local only, capped."""

from __future__ import annotations

import asyncio

import pytest

from kbos.brains import reflect, tree
from kbos.brains.nerves import nerves
from kbos.brains.senses import learning, senses
from kbos.memory.loop.consolidate import insight


def _docs(services):
    k = services.knowledge
    a = k.ingest_text("API", "# API\n\nThe CRM integration.", location="E:/Work/Acme/app/design.md", project="Acme")
    b = k.ingest_text("Sales", "# Sales\n\nThe CRM pipeline.", location="E:/Work/Acme/sales/pipeline.md", project="Acme")
    tree.invalidate()
    return a["document_id"], b["document_id"]


def test_senses_are_real_items_or_nothing(services):
    _docs(services)
    s = senses(services, "project:Acme/app")
    assert s["sight"]["latest"] and "API" in s["sight"]["latest"][0]["text"]                 # it read its import
    assert s["touch"]["nothing"] and s["taste"]["nothing"] and s["smell"]["nothing"]          # never invented
    for sense in ("sight", "hearing", "touch", "taste", "smell"):
        assert s[sense]["source"]


def test_nerves_count_shared_terms_and_pages(services):
    a, b = _docs(services)
    from kbos.vocab import store, tagger
    store.import_glossary(services.db.conn, {"scope": "global", "terms": [{"pref_label": "CRM", "type": "application-component"}]})
    for d in (a, b):
        tagger.tag_document(services.db.conn, services.settings, d)
    e = nerves(services, "project:Acme")
    assert e and {e[0]["a"], e[0]["b"]} == {"project:Acme/app", "project:Acme/sales"} and e[0]["terms"] == 1


def test_insights_land_in_their_brain_and_learning_counts(services):
    _docs(services)
    mem = services.memory
    mem.remember("Remember that Acme renews in March", kind="fact")
    mid = services.db.conn.execute("SELECT id FROM memories ORDER BY created_at DESC LIMIT 1").fetchone()[0]
    services.db.conn.execute("UPDATE memories SET scope='project:Acme' WHERE id=?", (mid,))
    insight(services.db.conn, "stale_memory", "Acme renewal may be old", "check it", [mid], "k1")
    assert services.db.conn.execute("SELECT scope FROM insights WHERE title='Acme renewal may be old'").fetchone()[0] == "project:Acme"
    assert not senses(services, "project:Acme")["smell"]["nothing"]
    days = learning(services, "project:Acme")["days"]
    assert sum(d["documents"] for d in days) == 2 and sum(d["memories"] for d in days) == 1


def test_thinking_is_off_by_default_local_only_and_writes_a_labelled_thought(services):
    _docs(services)
    assert services.settings.brains.reflect is False
    services.settings.brains.provider = "anthropic"
    with pytest.raises(reflect.ReflectError, match="local model only"):
        reflect.local_provider(services)
    services.settings.brains.provider = "stub"
    out = asyncio.run(reflect.think(services, "project:Acme"))
    row = services.db.conn.execute("SELECT kind, scope, body FROM insights WHERE id=?", (out["insight_id"],)).fetchone()
    assert row[0] == "thought" and row[1] == "project:Acme" and "A model's reflection, not a fact" in row[2]
    assert reflect.thoughts_today(services.db.conn) == 1
    with pytest.raises(reflect.ReflectError, match="nothing to think about"):
        asyncio.run(reflect.think(services, "project:Nobody"))
