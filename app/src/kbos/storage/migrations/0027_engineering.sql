-- M50: output tokens per eval case, so the model scoreboard can show output tokens per task.
ALTER TABLE eval_results ADD COLUMN tokens_out INTEGER NOT NULL DEFAULT 0;

-- M52: every narrow decision KBOS makes on its own (chat intent, memory gate, auto-tag), with what you did afterwards,
-- so a small model can be trained and checked against your own labels before it replaces the rules.
CREATE TABLE IF NOT EXISTS judgments (
  id TEXT PRIMARY KEY,
  task TEXT NOT NULL,                 -- intent | memory_gate | tag
  input TEXT NOT NULL,                -- the masked text decided on
  label TEXT NOT NULL,                -- what was decided
  source TEXT NOT NULL,               -- rules | judge | model
  ref TEXT,                           -- message / memory id it is about
  outcome TEXT,                       -- right | wrong (your later action said so), NULL = no signal yet
  correct_label TEXT,                 -- what it should have been, when you showed it
  created_at TEXT NOT NULL,
  updated_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_judgments_task ON judgments(task, created_at);
CREATE INDEX IF NOT EXISTS idx_judgments_ref ON judgments(ref);
