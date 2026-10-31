-- M42: board cards form a task graph (Taskmaster / Spec Kit): a card waits for the cards it depends on.
ALTER TABLE board_tasks ADD COLUMN depends_on TEXT NOT NULL DEFAULT '[]';   -- JSON list of card ids
ALTER TABLE board_tasks ADD COLUMN complexity INTEGER;                       -- 1-10, from the spec's tasks stage
ALTER TABLE board_tasks ADD COLUMN spec_id TEXT;                             -- data/specs/<spec_id>/ it came from

-- M44: shortcuts agents took on purpose (Ponytail's debt ledger), so they get paid back instead of forgotten.
CREATE TABLE IF NOT EXISTS debt (
  id TEXT PRIMARY KEY,
  scope TEXT,
  run_id TEXT,
  path TEXT NOT NULL DEFAULT '',
  note TEXT NOT NULL,
  created_at TEXT NOT NULL,
  resolved_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_debt_open ON debt(resolved_at, created_at);
