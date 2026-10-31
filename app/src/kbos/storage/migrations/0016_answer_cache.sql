-- 0016: answers to repeated questions (knowledge/cache.py). The key folds in the state the answer came from (your
-- library's version, memory, the active claims release, the model, the assistant profile), so any change misses.
CREATE TABLE answer_cache (
  key TEXT PRIMARY KEY,
  question TEXT NOT NULL,
  answer TEXT NOT NULL,
  citations TEXT NOT NULL DEFAULT '[]',
  provider TEXT NOT NULL DEFAULT '',
  model TEXT NOT NULL DEFAULT '',
  hits INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL,
  expires_at TEXT NOT NULL
);
CREATE INDEX idx_answer_cache_expires ON answer_cache(expires_at);
