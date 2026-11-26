"""Keyword retrieval: FTS5 BM25 → two ranked lists (any-term, all-terms) fused with RRF (k=60) + mild recency.

Why two lists: the OR list finds anything relevant; the AND list rewards passages that contain every key term.
RRF merges ranks without needing comparable scores (Cormack et al. 2009, docs/references/papers.md).
`coverage` (share of key terms present) is what decides "is this good enough to answer from".

Past LARGE passages the lists are ranked inside the FTS index alone and filtered by collection from an in-memory
map, and terms found in over COMMON of all passages leave the OR list (same top results, measured on 6.6M passages).
"""

from __future__ import annotations

import json
import math
import os
import re
import sqlite3
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from ..storage.db import DBOperationalError

STOPWORDS = set("""a an and are as at be been but by can could did do does for from had has have how i if in into is it its
me my of on or our should so than that the their them then there these they this to too was we were what when where which
who whom why will with would you your about tell know any all please""".split())

RRF_K = 60


@dataclass
class Hit:
    chunk_id: int
    document_id: str
    title: str
    heading: str
    text: str
    location: str
    source: str
    ts: str
    score: float = 0.0
    coverage: float = 0.0
    collection: str = "main"     # main = your own projects/notes · reference = kept for ideas/upgrades
    project: str = ""            # project folder label (set at import)
    dated: str = ""              # the date it mentions that matches the time the question asks about (M56)
    similarity: float = 0.0      # cosine to the question from the semantic list (0 = not in it)


def key_terms(query: str) -> list[str]:
    words = re.findall(r"[\w][\w\-\.]*[\w]|\w", query.lower())
    seen: list[str] = []
    for w in words:
        if (len(w) > 1 or w.isdigit()) and w not in STOPWORDS and w not in seen:
            seen.append(w)
    return seen


def _fts_query(terms: list[str], op: str) -> str:
    return f" {op} ".join('"' + t.replace('"', "") + '"' for t in terms)


# Every match is joined to its document before ranking. INDEXED BY makes those joins read the small covering indexes
# from migration 0010 instead of full passage rows: same rows, same order, a fraction of the disk reads (1M+ passages).
RANKED_SQL = """SELECT chunks_fts.rowid FROM chunks_fts
             CROSS JOIN chunks c {ci} ON c.id = chunks_fts.rowid CROSS JOIN documents d {di} ON d.id = c.document_id
             WHERE chunks_fts MATCH ? {src} ORDER BY bm25(chunks_fts, 4.0, 2.0, 1.0) LIMIT ?"""
FAST = {"ci": "INDEXED BY idx_chunks_search", "di": "INDEXED BY idx_documents_search"}


# ---- big libraries (LARGE+ passages): rank inside the FTS index only, then filter by collection from an in-memory map.
# Joining every match to its document costs one random disk read per match: 100k+ matches = minutes on a cold disk.
LARGE = 300_000
SLOW_SEARCH_S = 2.0          # a search slower than this logs its stage timings to kbos.log
POOL = 20_000                # best passages ranked per query before the collection filter; scoring every match is the
                             # cost, so a deep pool is nearly free and keeps minority collections (wiki, main) filled
COMMON = 0.25                # a term in more than this share of passages leaves the OR list (its BM25 weight is ~0)
_maps: dict[str, dict] = {}  # database file → {"codes": bytearray(chunk id → collection code), "names": [...], ...}
_pools: dict = {}            # (database, match) → (time, ranked ids): one answer searches 3 collections with one query


_lock = threading.Lock()     # the server warms the map in a thread while questions may already arrive


def _db_key(conn: sqlite3.Connection) -> str:
    path = next((r[2] for r in conn.execute("PRAGMA database_list") if r[1] == "main"), "")
    return os.path.normcase(os.path.abspath(path)) if path else str(id(conn))


def warm(db_path, full_index: bool = False) -> None:
    """Before the first question (the server calls this at start): build the collection map for a big library and read
    the full-text term index and passage-size table into the OS cache. A cold term costs seconds on a slow disk, a warm one milliseconds.
    full_index ([cache] preload_fts) also reads every posting list: the whole index once (GBs on a big library)."""
    from ..storage.db import open_file
    conn = open_file(os.path.abspath(db_path))
    try:
        top = conn.execute("SELECT max(rowid) FROM chunks").fetchone()[0] or 0
        if top >= LARGE:
            _collection_map(conn, _db_key(conn), top)
            conn.execute("SELECT count(*) FROM chunks_fts_idx").fetchone()
            # BM25 reads the stored size of every matched passage: millions of random reads for a common term on a cold
            # disk (minutes). The whole size table is small (tens of MB), so read it once, sequentially, now.
            conn.execute("SELECT sum(length(sz)) FROM chunks_fts_docsize").fetchone()
            if full_index:
                conn.execute("SELECT sum(length(block)) FROM chunks_fts_data").fetchone()
        _warm_vectors(conn)
    finally:
        conn.close()


def _warm_vectors(conn: sqlite3.Connection) -> None:
    """Load the semantic-search vectors now (shared by every later connection to this file), so the first question
    doesn't wait for them: a million vectors take about a minute to read. Skipped quietly when semantic search is off."""
    try:
        from ..config import load_settings
        from ..providers.embeddings import Embedder, _matrix
        e = Embedder(load_settings())
        if e.available:
            _matrix(conn, "embeddings", "chunk_id", e.key)
    except Exception:  # noqa: BLE001 - a warm-up must never stop the server from starting
        pass


def _collection_map(conn: sqlite3.Connection, key: str, top: int) -> dict:
    with _lock:
        return _build_map(conn, key, top)


def _build_map(conn: sqlite3.Connection, key: str, top: int) -> dict:
    """chunk id → collection code, one byte each (6.6M passages ≈ 7 MB). Read sequentially from the covering index,
    then topped up as new passages arrive. Only pre-selects: the final lookup re-checks every collection in SQL."""
    m = _maps.get(key)
    if m is None:
        m = _maps[key] = {"codes": bytearray(), "names": ["?"], "doc": {}, "max": 0}
    if top <= m["max"]:
        return m
    names, doc = m["names"], m["doc"]

    def code(coll: str) -> int:
        if coll not in names:
            names.append(coll)
        return names.index(coll)

    if not doc:
        for did, coll in conn.execute("SELECT id, collection FROM documents"):
            doc[did] = code(coll)
    codes = m["codes"]
    codes.extend(b"\0" * (top + 1 - len(codes)))
    for cid, did in conn.execute("SELECT id, document_id FROM chunks INDEXED BY idx_chunks_search WHERE id > ?", (m["max"],)):
        if cid > top:
            continue
        if did not in doc:                                  # a document added since the map was built
            row = conn.execute("SELECT collection FROM documents WHERE id = ?", (did,)).fetchone()
            doc[did] = code(row[0]) if row else 0
        codes[cid] = doc[did]
    m["max"] = top
    return m


DF_KEEP = 20_000             # terms whose passage counts are kept on disk
DF_GROWTH = 1.2              # a saved count is trusted until the library grows by 20 % (it only feeds the COMMON cut)


def _df_file(key: str) -> Path | None:
    """Saved term counts live next to the database (data/cache/<db>-df.json): counting a common term reads its whole
    posting list, which on a cold disk is the slowest part of the first questions after a restart."""
    if not key or not os.path.isabs(key):
        return None
    db = Path(key)
    return db.parent / "cache" / f"{db.stem}-df.json"


def _df_cache(key: str) -> dict:
    cache = _maps.get(key + "|df")
    if cache is None:
        cache = {}
        f = _df_file(key)
        try:
            if f and f.exists():
                cache = {t: tuple(v) for t, v in json.loads(f.read_text(encoding="utf-8")).items()}
        except (OSError, ValueError):
            cache = {}
        _maps[key + "|df"] = cache
    return cache


def _df(conn: sqlite3.Connection, key: str, term: str, top: int = 0) -> int:
    cache = _df_cache(key)
    hit = cache.get(term)
    if hit and top <= hit[1] * DF_GROWTH:
        return hit[0]
    n = conn.execute("SELECT count(*) FROM chunks_fts WHERE chunks_fts MATCH ?", ('"' + term.replace('"', "") + '"',)).fetchone()[0]
    with _lock:
        cache[term] = (n, top)
        while len(cache) > DF_KEEP:
            cache.pop(next(iter(cache)))
        f = _df_file(key)
        if f:
            try:
                from ..storage.atomic import atomic_write_json
                atomic_write_json(f, {t: list(v) for t, v in cache.items()}, indent=0)
            except OSError:
                pass                                       # the in-memory count still works
    return n


def _ranked_large(conn: sqlite3.Connection, terms: list[str], op: str, limit: int, collection: str | None,
                  top: int) -> list[int]:
    key = _db_key(conn)
    if op == "OR" and len(terms) > 1:
        t0 = time.perf_counter()
        rare = [t for t in terms if _df(conn, key, t, top) <= COMMON * top]
        _timing("df", t0)
        terms = rare or terms
    match = _fts_query(terms, op)
    t0 = time.perf_counter()
    hit = _pools.get((key, match))
    if hit and time.time() - hit[0] < 60:
        pool = hit[1]
    else:
        try:
            pool = [r[0] for r in conn.execute("SELECT rowid FROM chunks_fts WHERE chunks_fts MATCH ? "
                                               "ORDER BY bm25(chunks_fts, 4.0, 2.0, 1.0) LIMIT ?", (match, POOL))]
        except DBOperationalError:
            return []                                     # a malformed MATCH expression = no hits, as before
        if len(_pools) > 64:
            _pools.clear()
        _pools[(key, match)] = (time.time(), pool)
    _timing(op, t0)
    if not collection:
        return pool[:limit]
    m = _collection_map(conn, key, top)
    want = m["names"].index(collection) if collection in m["names"] else -1
    codes = m["codes"]                                    # 0 = not mapped yet: kept, the final lookup re-checks it
    return [cid for cid in pool if cid < len(codes) and codes[cid] in (want, 0)][:limit]


def _ranked(conn: sqlite3.Connection, match: str, limit: int, source: str | None, collection: str | None = None,
            terms: list[str] | None = None, op: str = "OR") -> list[int]:
    if terms and not source:
        top = conn.execute("SELECT max(rowid) FROM chunks").fetchone()[0] or 0
        if top >= LARGE:
            return _ranked_large(conn, terms, op, limit, collection, top)
    params: list = [match]
    src = ""
    if source:
        src, params = "AND d.source = ?", params + [source]
    if collection:
        src, params = src + " AND d.collection = ?", params + [collection]
    for hints in (FAST, {"ci": "", "di": ""}):            # without the indexes (a database not yet migrated): plain joins
        try:
            return [r[0] for r in conn.execute(RANKED_SQL.format(src=src, **hints), params + [limit])]
        except DBOperationalError as exc:
            if "no such index" not in str(exc):
                return []                                 # a malformed MATCH expression = no hits, as before
    return []


def _recency(ts: str) -> float:
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        age_days = max(0.0, (datetime.now(timezone.utc) - dt).total_seconds() / 86400)
        return math.exp(-age_days / 365)
    except ValueError:
        return 0.5


_stages = threading.local()   # per-search stage timings; a slow search logs them (kbos.log) so the cause is visible


def _timing(stage: str, t0: float) -> None:
    d = getattr(_stages, "d", None)
    if d is not None:
        d[stage] = d.get(stage, 0.0) + time.perf_counter() - t0


# Embedding models give unrelated text a cosine of 0.4-0.6, so similarity counts as "covers the question" only from
# here up (it still helps ranking below it). [knowledge] semantic_strong overrides it per install.
SEMANTIC_STRONG = 0.78


def search(conn: sqlite3.Connection, query: str, limit: int = 8, source: str | None = None,
           collection: str | None = None, semantic: list[tuple[int, float]] | None = None,
           semantic_strong: float = SEMANTIC_STRONG) -> list[Hit]:
    """BM25 (OR + AND lists) fused with RRF; `semantic` = [(chunk_id, cosine)] from the embedder joins as one more list."""
    _stages.d, t0 = {}, time.perf_counter()
    try:
        return _search(conn, query, limit, source, collection, semantic, semantic_strong)
    finally:
        took = time.perf_counter() - t0
        if took > SLOW_SEARCH_S:
            import logging
            logging.getLogger("kbos.search").warning("slow search %.1f s (%s) for %d terms", took,
                                                     ", ".join(f"{k} {v:.1f}s" for k, v in _stages.d.items()), len(key_terms(query)))
        _stages.d = None


def _search(conn, query, limit, source, collection, semantic, semantic_strong: float = SEMANTIC_STRONG) -> list[Hit]:
    terms = key_terms(query)
    if not terms and not semantic:
        return []
    terms = terms or [query.lower()]
    lists = [_ranked(conn, _fts_query(terms, "OR"), limit * 4, source, collection, terms, "OR")]
    if len(terms) > 1:
        lists.append(_ranked(conn, _fts_query(terms, "AND"), limit * 4, source, collection, terms, "AND"))
    sims = dict(semantic or [])
    if sims:
        lists.append([cid for cid, _ in semantic])
    fused: dict[int, float] = {}
    for ranked in lists:
        for rank, cid in enumerate(ranked):
            fused[cid] = fused.get(cid, 0.0) + 1.0 / (RRF_K + rank + 1)
    if not fused:
        return []
    ids = list(fused)
    # CROSS JOIN = look the few winning passages up by id. A plain JOIN let SQLite walk every document in the
    # collection instead (0.2 s per call on a big library vs 0.0005 s), with the same rows either way.
    q = f"""SELECT c.id, c.document_id, c.heading, c.text, d.title, d.location, d.source, d.ts, d.collection, d.project
            FROM chunks c CROSS JOIN documents d ON d.id = c.document_id WHERE c.id IN ({",".join("?" * len(ids))})"""
    params: list = list(ids)
    if source:                                   # vector hits are not pre-filtered, so filter here too
        q, params = q + " AND d.source = ?", params + [source]
    if collection:
        q, params = q + " AND d.collection = ?", params + [collection]
    hits = []
    t0 = time.perf_counter()
    for r in conn.execute(q, params):
        h = Hit(r[0], r[1], r[4], r[2], r[3], r[5], r[6], r[7], collection=r[8], project=r[9] or "")
        haystack = f"{h.title} {h.project} {h.heading} {h.text}".lower()
        h.coverage = sum(1 for t in terms if t in haystack) / len(terms)
        sim = min(1.0, sims.get(h.chunk_id, 0.0))
        h.similarity = round(sim, 4)
        if sim >= semantic_strong:               # only a really close meaning counts as covering the question
            h.coverage = max(h.coverage, sim)
        h.score = fused[h.chunk_id] * (0.85 + 0.15 * _recency(h.ts)) * (0.5 + 0.5 * max(h.coverage, sim))
        hits.append(h)
    _timing("rows", t0)
    hits.sort(key=lambda h: h.score, reverse=True)
    return hits[:limit]
