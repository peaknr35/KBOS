"""Semantic memory (M11): embeddings from any OpenAI-compatible `/embeddings` endpoint (Ollama, OpenAI, Gemini…).

Off unless `[models] embedding = "<provider>/<model>"`. Vectors are L2-normalized, truncated to `embedding_dim`, stored as
float16 (chunks → `embeddings`, memories → `memory_embeddings`). Search is brute-force cosine with numpy over an
in-memory matrix that reloads only when the vector count changes — fine for a few hundred thousand passages.
`embed_pending` fills missing vectors as a visible Job (`kbos embed`; `kbos sync` runs it for new files).
"""

from __future__ import annotations

import numpy as np
import httpx

from ..config import Settings, secret
from ..storage import activity

PRICE_PER_MTOK = {"openai": 0.02, "gemini": 0.0, "ollama": 0.0}   # USD per million input tokens (estimate only)
BATCH = 64
_INDEX: dict[tuple, tuple[int, list, np.ndarray]] = {}            # (db, table, model) → (count, ids, float16 matrix)


class Embedder:
    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None):
        spec = (settings.models.embedding or "").strip()
        self.provider, _, self.model = spec.partition("/")
        self.dim = settings.models.embedding_dim
        self.cfg = settings.providers.get(self.provider)
        self._transport = transport
        key_ok = bool(self.cfg) and (not self.cfg.api_key_env or bool(secret(self.cfg.api_key_env)))
        self.available = bool(spec and self.model and self.cfg and key_ok and settings.provider_allowed(self.provider))
        self.key = f"{spec}@{self.dim}"

    def embed(self, texts: list[str]) -> np.ndarray:
        """(n, dim) float32, L2-normalized. Raises httpx errors on failure (callers decide what to skip)."""
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        headers = {"Authorization": f"Bearer {secret(self.cfg.api_key_env)}"} if self.cfg.api_key_env else {}
        body: dict = {"model": self.model, "input": texts}
        if self.provider == "openai":
            body["dimensions"] = self.dim      # text-embedding-3 can shorten server-side
        with httpx.Client(transport=self._transport, timeout=120) as c:
            r = c.post(self.cfg.base_url.rstrip("/") + "/embeddings", json=body, headers=headers)
            r.raise_for_status()
        data = sorted(r.json()["data"], key=lambda d: d.get("index", 0))
        m = np.asarray([d["embedding"][: self.dim] for d in data], dtype=np.float32)
        return m / np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)

    def embed_one(self, text: str) -> np.ndarray | None:
        try:
            return self.embed([text[:2000]])[0]
        except (httpx.HTTPError, KeyError, ValueError):
            return None                          # semantic search quietly falls back to keywords


def _blob(v: np.ndarray) -> bytes:
    return v.astype(np.float16).tobytes()


def _matrix(conn, table: str, id_col: str, model: str) -> tuple[list, np.ndarray]:
    key = (id(conn), table, model)
    n = conn.execute(f"SELECT COUNT(*) FROM {table} WHERE model=?", (model,)).fetchone()[0]
    cached = _INDEX.get(key)
    if cached and cached[0] == n:
        return cached[1], cached[2]
    ids, vecs = [], []
    for i, blob in conn.execute(f"SELECT {id_col}, vector FROM {table} WHERE model=?", (model,)):
        ids.append(i)
        vecs.append(np.frombuffer(blob, dtype=np.float16))
    mat = np.vstack(vecs) if vecs else np.zeros((0, 1), dtype=np.float16)
    _INDEX[key] = (n, ids, mat)
    return ids, mat


def nearest(conn, embedder: Embedder, query: str, table: str = "embeddings", id_col: str = "chunk_id", k: int = 40) -> list[tuple]:
    """[(id, cosine)] best first; [] when semantic memory is off or the embedder is unreachable."""
    if not embedder or not embedder.available:
        return []
    ids, mat = _matrix(conn, table, id_col, embedder.key)
    if not ids:
        return []
    q = embedder.embed_one(query)
    if q is None or mat.shape[1] != q.shape[0]:
        return []
    sims = np.concatenate([mat[i:i + 20000].astype(np.float32) @ q for i in range(0, len(ids), 20000)])
    top = np.argsort(-sims)[:k]
    return [(ids[i], float(sims[i])) for i in top]


def memory_vectors(svc, ids: list[str]) -> dict[str, np.ndarray]:
    """Stored memory vectors (for semantic synapses in neuro/sleep.py)."""
    e = getattr(svc, "embedder", None)
    if not e or not e.available or not ids:
        return {}
    rows = svc.db.conn.execute(f"SELECT memory_id, vector FROM memory_embeddings WHERE model=? AND memory_id IN "
                               f"({','.join('?' * len(ids))})", (e.key, *ids)).fetchall()
    return {r[0]: np.frombuffer(r[1], dtype=np.float16).astype(np.float32) for r in rows}


def _pending(conn, model: str, include_code: bool, limit: int | None):
    """limit: None = all chunks, 0 = no chunks (memories only)."""
    chunks = [] if limit == 0 else conn.execute(
        """SELECT c.id, d.title, c.heading, c.text FROM chunks c JOIN documents d ON d.id = c.document_id
           LEFT JOIN embeddings e ON e.chunk_id = c.id AND e.model = ? WHERE e.chunk_id IS NULL"""
        + ("" if include_code else " AND d.source != 'code'") + " ORDER BY c.id" + (f" LIMIT {int(limit)}" if limit else ""),
        (model,)).fetchall()
    mems = conn.execute(
        """SELECT m.id, m.kind, m.content FROM memories m LEFT JOIN memory_embeddings e ON e.memory_id = m.id AND e.model = ?
           WHERE e.memory_id IS NULL AND m.status IN ('active','proposed','conflict')""", (model,)).fetchall()
    return ([(r[0], f"{r[1]}\n{r[2]}\n{r[3]}"[:2000]) for r in chunks], [(r[0], f"[{r[1]}] {r[2]}"[:2000]) for r in mems])


def embed_memories(svc) -> int:
    """Embed memories that have no vector yet (cheap; called inside the Sleep job). 0 when semantic memory is off."""
    e = getattr(svc, "embedder", None)
    if not e or not e.available:
        return 0
    conn = svc.db.conn
    _, mems = _pending(conn, e.key, False, 0)
    made = 0
    for start in range(0, len(mems), BATCH):
        batch = mems[start:start + BATCH]
        try:
            vecs = e.embed([t for _, t in batch])
        except (httpx.HTTPError, KeyError, ValueError):
            break
        for (i, _), v in zip(batch, vecs, strict=False):
            conn.execute("INSERT OR REPLACE INTO memory_embeddings (memory_id, model, dim, vector) VALUES (?,?,?,?)", (i, e.key, len(v), _blob(v)))
            made += 1
    return made


RAM_SHARE = 0.25   # semantic search holds every vector in one matrix: refuse to plan past a quarter of this machine's RAM


def total_ram() -> int:
    """Physical memory in bytes (0 when unknown)."""
    import os
    try:
        if os.name == "nt":
            import ctypes

            class MEMSTAT(ctypes.Structure):
                _fields_ = [("len", ctypes.c_ulong), ("load", ctypes.c_ulong), ("total", ctypes.c_ulonglong),
                            ("avail", ctypes.c_ulonglong), ("pt", ctypes.c_ulonglong), ("pa", ctypes.c_ulonglong),
                            ("vt", ctypes.c_ulonglong), ("va", ctypes.c_ulonglong), ("ve", ctypes.c_ulonglong)]
            m = MEMSTAT()
            m.len = ctypes.sizeof(MEMSTAT)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return int(m.total)
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    except (OSError, ValueError, AttributeError):
        return 0


def _dims(conn, model: str) -> int:
    r = conn.execute("SELECT vector FROM embeddings WHERE model=? LIMIT 1", (model,)).fetchone()
    if r:
        return len(r[0]) // 2
    m = model.lower()
    return 768 if "nomic" in m else 1536 if "3-small" in m or "ada" in m else 3072 if "3-large" in m else 1024


def vector_guard(conn, model: str, pending: int = 0) -> dict:
    """Size of the in-memory vector matrix once `pending` more passages are embedded, against this machine's RAM.
    Past RAM_SHARE, brute-force search is the bottleneck: use an ANN index (sqlite-vec / HNSW) or embed less."""
    have = conn.execute("SELECT COUNT(*) FROM embeddings WHERE model=?", (model,)).fetchone()[0]
    n = have + pending
    need = n * _dims(conn, model) * 2 * 2          # float16, and the build briefly holds two copies
    ram = total_ram()
    return {"vectors": n, "matrix_gb": round(need / 1e9, 2), "ram_gb": round(ram / 1e9, 1),
            "too_big": bool(ram and need > ram * RAM_SHARE)}


def estimate(svc, include_code: bool = False) -> dict:
    e = svc.embedder
    chunks, mems = _pending(svc.db.conn, e.key, include_code, None)
    tokens = sum(len(t) for _, t in chunks + mems) // 4
    return {"model": e.key, "available": e.available, "chunks": len(chunks), "memories": len(mems), "tokens": tokens,
            "cost_usd": round(tokens / 1e6 * PRICE_PER_MTOK.get(e.provider, 0.02), 4),
            "guard": vector_guard(svc.db.conn, e.key, len(chunks))}


def embed_pending(svc, include_code: bool = False, limit: int | None = None) -> dict:
    """Embed every chunk/memory without a vector for the current model, as a visible Job. Resumable."""
    from ..jobs import Job
    e = svc.embedder
    if not e.available:
        return {"skipped": "semantic memory is off ([models] embedding) or its provider has no key"}
    conn = svc.db.conn
    chunks, mems = _pending(conn, e.key, include_code, limit)
    work = [("chunk", i, t) for i, t in chunks] + [("memory", i, t) for i, t in mems]
    done = tokens = failed = 0
    with Job(svc, f"Embed ({e.model})", total=len(work), unit="passages", kind="ingest") as job:
        for start in range(0, len(work), BATCH):
            batch = work[start:start + BATCH]
            job.progress(start, current=batch[0][2][:80])
            try:
                vecs = e.embed([t for _, _, t in batch])
            except (httpx.HTTPError, KeyError, ValueError) as exc:
                failed += len(batch)
                job.log(f"batch failed: {str(exc)[:120]}")
                continue
            for (kind, i, t), v in zip(batch, vecs, strict=False):
                if kind == "chunk":
                    conn.execute("INSERT OR REPLACE INTO embeddings (chunk_id, model, dim, vector) VALUES (?,?,?,?)", (i, e.key, len(v), _blob(v)))
                else:
                    conn.execute("INSERT OR REPLACE INTO memory_embeddings (memory_id, model, dim, vector) VALUES (?,?,?,?)",
                                 (i, e.key, len(v), _blob(v)))
                tokens += len(t) // 4
            done += len(batch)
            if start // BATCH % 50 == 49:       # a whole library takes hours: every ~50 batches, let a waiting job go first
                job.yield_turn()
        job.progress(done, force=True)
        cost = round(tokens / 1e6 * PRICE_PER_MTOK.get(e.provider, 0.02), 6)
        job.log(f"{done} embedded · {failed} failed · ≈${cost:.4f}")
    activity(conn, "usage", f"Embeddings with {e.provider}: {tokens} tokens", {"role": "embed", "persona": "embed", "provider": e.provider,
             "model": e.model, "tokens_in": tokens, "tokens_out": 0, "cost_usd": cost, "latency_ms": 0})
    return {"embedded": done, "failed": failed, "tokens": tokens, "cost_usd": cost}
