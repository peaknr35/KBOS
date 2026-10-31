-- M51: code mode. One row per running agent script: the one-time token's hash, what the agent may call, how many
-- calls it made, the evidence it gathered. Deleted when the script ends; expired rows are refused.
CREATE TABLE IF NOT EXISTS tool_sessions (
  token_hash TEXT PRIMARY KEY,
  run_id TEXT,
  task_id TEXT,
  persona TEXT NOT NULL DEFAULT '',
  role TEXT NOT NULL DEFAULT '',
  allowed TEXT NOT NULL DEFAULT '[]',
  calls INTEGER NOT NULL DEFAULT 0,
  evidence TEXT NOT NULL DEFAULT '[]',
  expires_at TEXT NOT NULL,
  created_at TEXT NOT NULL
);
