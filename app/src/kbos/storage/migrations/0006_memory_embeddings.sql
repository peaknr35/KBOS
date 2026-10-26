-- 0006: semantic memory (M11). Chunk vectors use the existing `embeddings` table; memories get their own.
-- Vectors are float16, L2-normalized, truncated to [models] embedding_dim (default 256).
CREATE TABLE IF NOT EXISTS memory_embeddings (
  memory_id TEXT PRIMARY KEY REFERENCES memories(id) ON DELETE CASCADE,
  model TEXT NOT NULL,
  dim INTEGER NOT NULL,
  vector BLOB NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_embeddings_model ON embeddings(model);
