-- M54: the mistake log (memory/procedural/failures.py). One row per agent output you corrected or rejected: what it
-- did, what it should have done, who caught it, how bad it was and the fix. Repeats (or one bad enough) are promoted
-- to a proposed lesson plus a draft eval case; rule_id links the rows that were promoted together.
-- Severity: 1 cosmetic · 2 wrong but caught · 3 reached a person or system · 4 money, data or trust damaged · 5 irreversible.
CREATE TABLE failures (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  created_at TEXT NOT NULL,
  task TEXT NOT NULL,
  agent TEXT NOT NULL DEFAULT '',           -- role:writer, team:<key>, role:chat, proactive, ...
  model TEXT NOT NULL DEFAULT '',
  category TEXT NOT NULL DEFAULT 'other',
  key TEXT NOT NULL,                        -- fingerprint: the same mistake gets the same key
  did TEXT NOT NULL DEFAULT '',
  should TEXT NOT NULL DEFAULT '',
  caught_by TEXT NOT NULL DEFAULT 'you',    -- you | verifier | judge
  severity INTEGER NOT NULL DEFAULT 2 CHECK (severity BETWEEN 1 AND 5),
  fix TEXT NOT NULL DEFAULT '',
  ref TEXT NOT NULL DEFAULT '',             -- run:<id>, answer:<id>, claim:<id>, nudge:<id>
  client TEXT NOT NULL DEFAULT 'internal',
  rule_id TEXT
);
CREATE INDEX failures_key ON failures (key);
CREATE INDEX failures_open ON failures (rule_id, created_at);

CREATE TABLE failure_rules (
  rule_id TEXT PRIMARY KEY,                 -- R-001, R-002, ...
  key TEXT NOT NULL UNIQUE,
  lesson_id TEXT,                           -- the proposed lesson it became (approve it on Today / kbos lessons)
  status TEXT NOT NULL DEFAULT 'draft',     -- draft | active
  created_at TEXT NOT NULL
);
