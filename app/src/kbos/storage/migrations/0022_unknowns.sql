-- M35: research that ends in a decision. Each unknown names the decision it affects (or waits under "later"),
-- the evidence that would answer it, the cheapest test and a time limit; it ends in proceed / change / stop.
CREATE TABLE IF NOT EXISTS unknowns (
  id TEXT PRIMARY KEY,
  scope TEXT NOT NULL DEFAULT 'global',
  question TEXT NOT NULL,
  category TEXT NOT NULL DEFAULT 'technical',   -- product | technical | design
  decision_id TEXT REFERENCES decisions(id) ON DELETE SET NULL,
  evidence_needed TEXT NOT NULL DEFAULT '',
  cheapest_test TEXT NOT NULL DEFAULT '',
  due_on TEXT,                                   -- YYYY-MM-DD: the time limit
  status TEXT NOT NULL DEFAULT 'open',           -- open | answered | later | parked
  note TEXT NOT NULL DEFAULT '',                 -- why it is under "later" (no decision, queue full)
  finding TEXT NOT NULL DEFAULT '',
  outcome TEXT NOT NULL DEFAULT '',              -- proceed | change | stop
  next_task_id TEXT,
  created_at TEXT NOT NULL,
  answered_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_unknowns_status ON unknowns(status, due_on);
