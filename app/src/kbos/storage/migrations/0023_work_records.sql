-- M37: finished work becomes searchable experience. One record per finished run (or board card): its brief,
-- done-when, deliverable, rubric verdicts and decisions in one place; the deliverable is also in the knowledge base
-- (collection 'work'). Rubric verdicts are stored for the first time (every verification and every `kbos grade`).
CREATE TABLE IF NOT EXISTS work_records (
  id TEXT PRIMARY KEY,
  run_id TEXT NOT NULL UNIQUE,
  card_id TEXT,
  kind TEXT NOT NULL DEFAULT 'run',            -- run | team | loop | council
  team TEXT NOT NULL DEFAULT '',
  title TEXT NOT NULL,
  goal TEXT NOT NULL DEFAULT '',
  brief TEXT NOT NULL DEFAULT '',
  done_when TEXT NOT NULL DEFAULT '',
  deliverable_kind TEXT NOT NULL DEFAULT 'report',
  outcome TEXT NOT NULL,                       -- passed | accepted (you accepted known issues) | done
  rubrics TEXT NOT NULL DEFAULT '[]',          -- JSON: the rubrics it was graded against
  verdicts TEXT NOT NULL DEFAULT '[]',         -- JSON: [{rubric, passed, detail}] of the final verification
  files TEXT NOT NULL DEFAULT '[]',            -- JSON: the deliverable files in the run's workspace
  decision_ids TEXT NOT NULL DEFAULT '[]',
  scope TEXT NOT NULL DEFAULT 'global',
  document_id TEXT,                            -- the deliverable in the knowledge base (collection 'work')
  tokens INTEGER NOT NULL DEFAULT 0,
  cost_usd REAL NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_work_created ON work_records(created_at);

CREATE TABLE IF NOT EXISTS rubric_verdicts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id TEXT,
  rubric TEXT NOT NULL,
  passed INTEGER NOT NULL,                     -- 1 pass · 0 fail
  detail TEXT NOT NULL DEFAULT '',
  source TEXT NOT NULL DEFAULT 'verifier',     -- verifier | grade
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_rubric_verdicts ON rubric_verdicts(rubric, created_at);
