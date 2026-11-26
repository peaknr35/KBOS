"""Clicking a brain neuron opens the same item as before, without sorting the whole library per click."""

from __future__ import annotations

from fastapi.testclient import TestClient

from kbos.api.app import create_app
from kbos.api.routes_brain import REGION_ITEMS
from kbos.services import Services
from tests.conftest import make_settings


def _client(tmp_path, monkeypatch, n_docs=60):
    monkeypatch.delenv("KBOS_API_TOKEN", raising=False)
    svc = Services(make_settings(tmp_path), db_path=tmp_path / "k.sqlite")
    with svc.db.conn:
        for d in range(n_docs):
            svc.db.conn.execute(
                "INSERT INTO documents (id, source, source_id, title, location, content_hash, ts, ingested_at, collection) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                (f"doc{d:03}", "wiki" if d % 9 == 0 else "markdown", f"/x/{d}", f"Doc {d}", f"/x/{d}", str(d), "2026-10-01",
                 f"2026-10-{1 + d % 20:02}T00:00:00+00:00", "wiki" if d % 9 == 0 else "main"))
    return TestClient(create_app(svc)), svc


def test_clicked_knowledge_neuron_opens_the_same_item_as_the_ordered_list(tmp_path, monkeypatch):
    c, svc = _client(tmp_path, monkeypatch)
    q = REGION_ITEMS["temporal"][0][1]
    ordered = [r[0] for r in svc.db.conn.execute(q)]                 # the list a click indexes into
    total = len(ordered)
    for n, of in ((0, 10), (3, 10), (9, 10), (5, 100), (59, 60)):
        r = c.get("/api/brain/item", params={"region": "temporal", "n": n, "of": of}).json()
        k = min(total - 1, (n * total) // of if of > n else n)
        assert r["index"] == k and r["total"] == total
        assert ordered[k] in str(r)                                   # that exact document


def test_knowledge_order_reads_its_index(tmp_path, monkeypatch):
    _, svc = _client(tmp_path, monkeypatch, n_docs=5)
    q = REGION_ITEMS["temporal"][0][1]
    plan = " ".join(r[3] for r in svc.db.conn.execute("EXPLAIN QUERY PLAN " + q + " LIMIT 1 OFFSET 3"))
    assert "idx_documents_brain_order" in plan, plan
