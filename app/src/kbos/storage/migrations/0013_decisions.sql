-- 0013: decision records (memory/decisions.py). What you decided, on what evidence, assuming what, and what would change
-- it; revisited by sleep on review_on, and the outcome becomes a memory so the next decision can learn from it.
CREATE TABLE decisions (
  id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  question TEXT NOT NULL DEFAULT '',
  options TEXT NOT NULL DEFAULT '[]',          -- JSON list
  conclusion TEXT NOT NULL DEFAULT '',
  assumptions TEXT NOT NULL DEFAULT '[]',      -- JSON list: premises the conclusion needs
  flips_if TEXT NOT NULL DEFAULT '[]',         -- JSON list: what would change it
  evidence_ids TEXT NOT NULL DEFAULT '[]',     -- JSON list: memory / claim / run source ids
  decided_by TEXT NOT NULL DEFAULT 'user',     -- user | kbos (a run's draft, until you confirm it)
  status TEXT NOT NULL DEFAULT 'decided',      -- open | decided | reviewed
  review_on TEXT,                              -- YYYY-MM-DD
  outcome TEXT NOT NULL DEFAULT '',
  lesson_memory_id TEXT REFERENCES memories(id) ON DELETE SET NULL,
  run_id TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX idx_decisions_review ON decisions(status, review_on);
