-- M56: dates written in your documents (knowledge/dates.py), one row per date span a passage mentions, so a question
-- about "March" finds the passage that says March. Filled at import for new and changed documents; older ones get
-- theirs with `kbos index-dates` (or when they next change).
CREATE TABLE IF NOT EXISTS chunk_dates (
  chunk_id INTEGER NOT NULL,
  document_id TEXT NOT NULL,
  day_from TEXT NOT NULL,
  day_to TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_chunk_dates_chunk ON chunk_dates(chunk_id);
CREATE INDEX IF NOT EXISTS idx_chunk_dates_doc ON chunk_dates(document_id);
