-- 0012: clicking a Knowledge dot on the brain looks up "item k" in this exact order: wiki pages first, then newest
-- imports. Without an index SQLite sorted every document per click (90 s on 267k documents). With it, the lookup
-- walks the index. The expression must match routes_brain.REGION_ITEMS["temporal"] exactly. Results are identical.
CREATE INDEX IF NOT EXISTS idx_documents_brain_order ON documents((source = 'wiki') DESC, ingested_at DESC, id);
