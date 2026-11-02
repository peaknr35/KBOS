-- M57: time-saved measurement. One row per timed question or case: done the usual way (baseline, timed by a person)
-- or with KBOS (assisted, from start until a person says the answer is agreed). Whether the problem came back, and
-- what the assisted answer cost. Every number is entered or triggered by a person; nothing is estimated.
CREATE TABLE IF NOT EXISTS timings (
  id TEXT PRIMARY KEY,
  label TEXT NOT NULL,
  mode TEXT NOT NULL,          -- baseline | assisted
  started_at TEXT NOT NULL,
  ended_at TEXT,
  minutes REAL,
  recurred INTEGER,            -- 1 = the problem came back, 0 = it held, NULL = not known yet
  cost_usd REAL,
  note TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_timings_mode ON timings(mode, started_at);
