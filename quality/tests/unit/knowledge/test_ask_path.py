"""The ask path: one evidence() call embeds the question once and scans the vectors once, with the same passages as
embedding it again for every collection; the top-k step returns exactly what a full stable sort returns."""

from __future__ import annotations

import re

import numpy as np

from kbos.providers import embeddings as E

DIM = 16


class CountingEmbedder:
    """Stands in for providers.embeddings.Embedder: a bag-of-words vector, and a count of every question embedded."""

    available = True
    key = "fake/words@16"

    def __init__(self):
        self.calls: list[str] = []

    def vector(self, text: str) -> np.ndarray:
        v = np.zeros(DIM, dtype=np.float32)
        for w in re.findall(r"\w+", text.lower()):
            v[sum(ord(c) for c in w) % DIM] += 1.0
        return v / max(float(np.linalg.norm(v)), 1e-9)

    def embed_one(self, text: str):
        self.calls.append(text)
        return self.vector(text)


def _library(services) -> CountingEmbedder:
    """Notes in every collection evidence() searches, each passage with a stored vector."""
    E._INDEX.clear()
    fake = CountingEmbedder()
    kb = services.knowledge
    kb.embedder = fake
    for i in range(6):
        kb.ingest_text(f"Atlas ledger note {i}", f"# Atlas {i}\n\nThe Atlas ledger runs on Postgres, decision {i} of the storage review.")
    kb.ingest_text("Borrowed ledger design", "# Ledger ideas\n\nAnother project keeps its ledger in SQLite with a write-ahead log.",
                   collection="reference")
    kb.ingest_text("Atlas wiki page", "# Atlas\n\nAtlas is the billing project. Its ledger database is Postgres.", collection="wiki")
    kb.ingest_text("Ledger migration run", "# Result\n\nThe Atlas ledger migration to Postgres finished and was accepted.", collection="work")
    conn = services.db.conn
    for cid, heading, text in conn.execute("SELECT id, heading, text FROM chunks").fetchall():
        conn.execute("INSERT OR REPLACE INTO embeddings (chunk_id, model, dim, vector) VALUES (?,?,?,?)",
                     (cid, fake.key, DIM, E._blob(fake.vector(f"{heading} {text}"))))
    return fake


# "ideas" asks for reference material too, so all four collections (main, reference, wiki, work) are searched
QUESTION = "Which database does the Atlas ledger use, and any ideas to upgrade it?"


def test_evidence_embeds_the_question_exactly_once(services, monkeypatch):
    fake = _library(services)
    searched: list[str] = []
    real = services.knowledge.search
    monkeypatch.setattr(services.knowledge, "search", lambda *a, **k: (searched.append(k.get("collection")), real(*a, **k))[1])
    packet = services.knowledge.evidence(QUESTION)
    assert searched == ["main", "reference", "wiki", "work"]
    assert packet.items
    assert fake.calls == [QUESTION]                       # four searches, one embedding


def test_evidence_is_the_same_as_embedding_for_every_collection(services, monkeypatch):
    """The shared vector and the shared scan change the cost, not the passages or their order."""
    fake = _library(services)
    shared = services.knowledge.evidence(QUESTION)
    assert len(fake.calls) == 1
    real = E.nearest
    monkeypatch.setattr(E, "nearest", lambda *a, vector=None, **k: real(*a, **k))    # the old way: embed and scan each time
    fake.calls.clear()
    separate = services.knowledge.evidence(QUESTION)
    assert len(fake.calls) == 4
    assert shared.to_json() == separate.to_json()
    assert (shared.strong, shared.missing, shared.used_reference) == (separate.strong, separate.missing, separate.used_reference)
    assert any(h.similarity > 0 for h in services.knowledge.search(QUESTION, collection="main"))   # the semantic list was in play


def test_a_plain_search_still_embeds_for_itself(services):
    fake = _library(services)
    services.knowledge.search(QUESTION, collection="main")
    services.knowledge.search(QUESTION, collection="wiki")
    assert len(fake.calls) == 2


def test_nothing_is_embedded_when_no_vectors_are_stored(services):
    E._INDEX.clear()
    fake = CountingEmbedder()
    services.knowledge.embedder = fake
    services.knowledge.ingest_text("Atlas", "# Atlas\n\nThe Atlas ledger runs on Postgres.")
    services.knowledge.evidence(QUESTION)
    assert fake.calls == []


def test_top_k_matches_a_full_stable_sort():
    rng = np.random.default_rng(7)
    for n, k in [(1, 5), (5, 5), (40, 8), (1000, 48), (1000, 96), (1000, 1000), (1000, 0), (5000, 1)]:
        sims = rng.random(n).astype(np.float32)
        assert E._top_k(sims, k).tolist() == np.argsort(-sims, kind="stable")[:k].tolist()
    ties = np.round(rng.random(2000), 1).astype(np.float32)          # 11 distinct values: ties everywhere, also at the cut
    for k in (1, 7, 48, 500, 1999):
        assert E._top_k(ties, k).tolist() == np.argsort(-ties, kind="stable")[:k].tolist()
    same = np.ones(300, dtype=np.float32)
    assert E._top_k(same, 10).tolist() == list(range(10))


def test_a_reused_scan_is_a_prefix_of_the_bigger_one(services):
    fake = _library(services)
    conn = services.db.conn
    qv = E.QueryVector(fake, QUESTION)
    wide = E.nearest(conn, fake, QUESTION, k=6, vector=qv)
    assert E.nearest(conn, fake, QUESTION, k=3, vector=qv) == wide[:3] == E.nearest(conn, fake, QUESTION, k=3)
    more = E.nearest(conn, fake, QUESTION, k=9, vector=qv)            # asks for more than was kept: scans again, no new embedding
    assert more[:6] == wide and len(more) == 9
    assert fake.calls.count(QUESTION) == 2                            # once for the shared vector, once for the plain call
