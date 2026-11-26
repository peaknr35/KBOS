"""The Knowledge screen's document list stays fast on big libraries and returns exactly what it did before."""

from __future__ import annotations

from kbos.services import Services
from tests.conftest import make_settings

OLD_DOCUMENTS_SQL = """SELECT d.id, d.source, d.title, d.location, d.ts, d.ingested_at, d.collection, d.project, COUNT(c.id) AS chunks
   FROM documents d LEFT JOIN chunks c ON c.document_id = d.id
   GROUP BY d.id ORDER BY d.ingested_at DESC LIMIT ?"""


def _library(tmp_path, n_docs=120):
    svc = Services(make_settings(tmp_path), db_path=tmp_path / "k.sqlite")
    conn = svc.db.conn
    cid = 0
    with conn:
        for d in range(n_docs):
            conn.execute("INSERT INTO documents (id, source, source_id, title, location, content_hash, ts, ingested_at, collection, project) "
                         "VALUES (?,?,?,?,?,?,?,?,?,?)",
                         (f"doc{d:03}", "markdown", f"/x/{d}", f"Doc {d}", f"/x/{d}", str(d), "2026-10-01",
                          f"2026-10-{1 + d % 28:02}T{d % 24:02}:00:00+00:00", "main", f"p{d % 7}"))
            for _ in range(d % 5):                        # some documents have no passages at all
                cid += 1
                conn.execute("INSERT INTO chunks (id, document_id, ord, heading, text) VALUES (?,?,?,?,?)", (cid, f"doc{d:03}", 0, "", "x"))
    return svc


def test_document_list_identical_to_the_old_query(tmp_path):
    svc = _library(tmp_path)
    for limit in (5, 50, 200):
        old = [dict(r) for r in svc.db.conn.execute(OLD_DOCUMENTS_SQL, (limit,))]
        assert svc.knowledge.documents(limit) == old


def test_document_list_and_last_import_read_the_ingested_index(tmp_path):
    conn = _library(tmp_path, n_docs=10).db.conn
    plan = [r[3] for r in conn.execute("EXPLAIN QUERY PLAN SELECT d.id FROM documents d ORDER BY d.ingested_at DESC LIMIT 200")]
    assert any("idx_documents_ingested" in p for p in plan), plan
    plan = [r[3] for r in conn.execute("EXPLAIN QUERY PLAN SELECT MAX(ingested_at) FROM documents")]
    assert any("idx_documents_ingested" in p for p in plan), plan
