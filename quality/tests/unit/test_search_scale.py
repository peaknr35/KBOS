"""Search stays fast on big libraries without changing what it returns.

On 1M+ passages the ranking join used to read a full passage row per match from disk (minutes on a cold disk).
It now reads covering indexes (migration 0010). These tests pin both halves: the plan, and identical results.
"""

from __future__ import annotations

import importlib
import random

from kbos.services import Services
from tests.conftest import make_settings

S = importlib.import_module("kbos.knowledge.search")   # the module (kbos.knowledge re-exports a function named search)

WORDS = ("ledger postgres memory budget launch granite kitchen invoice roadmap sprint python search cache "
         "release review design client booking dashboard wiki claim sleep agent worker").split()


def _library(tmp_path, n_docs=300, chunks_per_doc=12):
    """A synthetic library: thousands of passages over a shared vocabulary, in three collections, two sources."""
    svc = Services(make_settings(tmp_path), db_path=tmp_path / "k.sqlite")
    rnd = random.Random(7)
    conn = svc.db.conn
    cid = 0
    with conn:
        for d in range(n_docs):
            coll = rnd.choice(["main", "main", "reference", "wiki"])
            src = rnd.choice(["markdown", "pdf"])
            conn.execute("INSERT INTO documents (id, source, source_id, title, location, content_hash, ts, ingested_at, collection) "
                         "VALUES (?,?,?,?,?,?,?,?,?)",
                         (f"doc{d}", src, f"/x/{d}", f"Doc {d} {rnd.choice(WORDS)}", f"/x/{d}", str(d), "2026-10-01", "2026-10-01", coll))
            for _ in range(chunks_per_doc):
                cid += 1
                text = " ".join(rnd.choice(WORDS) for _ in range(rnd.randint(8, 40)))
                conn.execute("INSERT INTO chunks (id, document_id, ord, heading, text) VALUES (?,?,?,?,?)", (cid, f"doc{d}", 0, "", text))
                conn.execute("INSERT INTO chunks_fts (rowid, title, heading, text) VALUES (?,?,?,?)", (cid, f"Doc {d}", "", text))
    return svc


def _plain(conn, match, limit, source=None, collection=None):
    """The pre-0010 query: the reference for 'same results'."""
    src, params = "", [match]
    if source:
        src, params = "AND d.source = ?", params + [source]
    if collection:
        src, params = src + " AND d.collection = ?", params + [collection]
    sql = S.RANKED_SQL.format(src=src, ci="", di="").replace("CROSS JOIN", "JOIN")
    return [r[0] for r in conn.execute(sql, params + [limit])]


def test_ranking_reads_covering_indexes_not_passage_rows(tmp_path):
    conn = _library(tmp_path, n_docs=20).db.conn
    plan = " | ".join(r[3] for r in conn.execute(
        "EXPLAIN QUERY PLAN " + S.RANKED_SQL.format(src="AND d.collection = ?", **S.FAST), ('"ledger" OR "memory"', "main", 32)))
    assert plan.startswith("SCAN chunks_fts VIRTUAL TABLE")          # the full-text index drives the query
    assert "COVERING INDEX idx_chunks_search" in plan, plan          # never the passage rows themselves
    assert "COVERING INDEX idx_documents_search" in plan, plan


def test_results_identical_to_the_plain_join(tmp_path):
    conn = _library(tmp_path).db.conn                                 # 3,600 passages
    queries = ['"ledger" OR "memory" OR "launch"', '"granite" AND "kitchen"', '"wiki" OR "claim"', '"nothing-matches"']
    for q in queries:
        for source, coll in [(None, None), (None, "main"), (None, "reference"), (None, "wiki"), ("pdf", "main"), ("markdown", None)]:
            assert S._ranked(conn, q, 32, source, coll) == _plain(conn, q, 32, source, coll), (q, source, coll)


def test_full_search_unchanged_and_survives_a_missing_index(tmp_path):
    svc = _library(tmp_path)
    conn = svc.db.conn
    before = [(h.chunk_id, round(h.score, 9)) for h in S.search(conn, "ledger memory launch plan", limit=8, collection="main")]
    assert before
    conn.execute("DROP INDEX idx_chunks_search")                      # an un-migrated database: plain joins, same answer
    after = [(h.chunk_id, round(h.score, 9)) for h in S.search(conn, "ledger memory launch plan", limit=8, collection="main")]
    assert after == before


def test_winning_passages_are_fetched_by_id(tmp_path):
    """The last step looks the few winners up by id; it must never walk every document in a collection."""
    conn = _library(tmp_path, n_docs=40).db.conn
    seen: list[str] = []
    conn.set_trace_callback(seen.append)
    S.search(conn, "ledger memory launch", limit=6, collection="main")
    conn.set_trace_callback(None)
    fetch = next(q for q in seen if "c.text" in q and "IN (" in q)
    plan = [r[3] for r in conn.execute("EXPLAIN QUERY PLAN " + fetch)]
    assert plan[0].startswith("SEARCH c USING INTEGER PRIMARY KEY"), plan


def test_big_library_path_keeps_the_collection_and_the_best_passages(tmp_path, monkeypatch):
    """Past LARGE passages, ranking runs inside the full-text index and the collection is filtered from a map.
    It must return only that collection, and agree with the exact join on the best passages."""
    conn = _library(tmp_path).db.conn
    monkeypatch.setattr(S, "LARGE", 1)
    S._maps.clear(); S._pools.clear()
    coll_of = {cid: c for cid, c in conn.execute("SELECT c.id, d.collection FROM chunks c JOIN documents d ON d.id = c.document_id")}
    for terms in (["ledger", "memory", "launch"], ["granite", "kitchen"], ["wiki", "claim"]):
        for coll in ("main", "reference", "wiki"):
            got = S._ranked(conn, S._fts_query(terms, "OR"), 24, None, coll, terms, "OR")
            exact = _plain(conn, S._fts_query(terms, "OR"), 24, None, coll)
            assert got and all(coll_of[c] == coll for c in got), (terms, coll)
            assert len(set(got[:6]) & set(exact[:6])) >= 4, (terms, coll)


def test_big_library_map_sees_passages_added_later(tmp_path, monkeypatch):
    svc = _library(tmp_path, n_docs=30)
    conn = svc.db.conn
    monkeypatch.setattr(S, "LARGE", 1)
    S._maps.clear(); S._pools.clear()
    assert S.search(conn, "zeppelin", collection="wiki") == []
    with conn:
        conn.execute("INSERT INTO documents (id, source, source_id, title, location, content_hash, ts, ingested_at, collection) "
                     "VALUES ('late','markdown','/late','Late','/late','h','2026-10-26','2026-10-26','wiki')")
        conn.execute("INSERT INTO chunks (id, document_id, ord, heading, text) VALUES (99999,'late',0,'','zeppelin hangar notes')")
        conn.execute("INSERT INTO chunks_fts (rowid, title, heading, text) VALUES (99999,'Late','','zeppelin hangar notes')")
    S._pools.clear()
    assert [h.chunk_id for h in S.search(conn, "zeppelin", collection="wiki")] == [99999]
    assert S.search(conn, "zeppelin", collection="main") == []


def test_term_counts_survive_a_restart(tmp_path, monkeypatch):
    """Counting a common term reads its whole posting list (the slow part of first questions on a cold disk), so the
    counts are saved next to the database and reused after a restart until the library grows by 20 %."""
    conn = _library(tmp_path, n_docs=30).db.conn
    monkeypatch.setattr(S, "LARGE", 1)
    S._maps.clear(); S._pools.clear()
    before = [h.chunk_id for h in S.search(conn, "ledger memory launch")]
    saved = tmp_path / "cache" / "k-df.json"
    assert saved.exists() and "ledger" in saved.read_text(encoding="utf-8")
    S._maps.clear(); S._pools.clear()                     # a restart: in-memory caches gone
    counted = []
    real = S._df

    def spy(conn, key, term, top=0):
        hit = S._df_cache(key).get(term)
        if not (hit and top <= hit[1] * S.DF_GROWTH):
            counted.append(term)
        return real(conn, key, term, top)
    monkeypatch.setattr(S, "_df", spy)
    assert [h.chunk_id for h in S.search(conn, "ledger memory launch")] == before
    assert counted == []                                  # every count came from disk
