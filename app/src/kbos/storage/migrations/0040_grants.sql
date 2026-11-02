-- Access that ends (M65): one written job, more access only for it, and the access switches itself off.
-- scope: computer | connector:<name>. level: commands | full (computer) or use (connector).
CREATE TABLE IF NOT EXISTS grants (
  id TEXT PRIMARY KEY,
  scope TEXT NOT NULL,
  level TEXT NOT NULL,
  job TEXT NOT NULL,             -- the one written job this access is for
  run_id TEXT,                   -- set: only that run gets it, and it ends when the run finishes
  approved_by TEXT NOT NULL DEFAULT 'you',
  created_at TEXT NOT NULL,
  expires_at TEXT NOT NULL,
  ended_at TEXT,
  ended_reason TEXT
);
CREATE INDEX IF NOT EXISTS idx_grants_open ON grants(scope, ended_at, expires_at);
