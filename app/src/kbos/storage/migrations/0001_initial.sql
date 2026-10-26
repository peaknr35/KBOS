-- 0001_initial: the whole KBOS schema. Never edit after it ships; add 0002_*.sql instead.
-- Ownership of each table is documented in docs/data-model.md.

-- ---------- conversation archive ----------
CREATE TABLE conversations (
  id TEXT PRIMARY KEY,
  title TEXT NOT NULL DEFAULT '',
  channel TEXT NOT NULL DEFAULT 'web',          -- web | cli | whatsapp | obsidian
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE messages (
  id TEXT PRIMARY KEY,
  conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
  role TEXT NOT NULL,                           -- user | assistant
  content TEXT NOT NULL,
  citations TEXT NOT NULL DEFAULT '[]',         -- JSON list of evidence items
  provider TEXT, model TEXT,
  tokens_in INTEGER DEFAULT 0, tokens_out INTEGER DEFAULT 0,
  created_at TEXT NOT NULL
);
CREATE INDEX idx_messages_conv ON messages(conversation_id, created_at);

-- ---------- knowledge sources ----------
CREATE TABLE documents (
  id TEXT PRIMARY KEY,
  source TEXT NOT NULL,                         -- markdown | obsidian | pdf | notion | web | note
  source_id TEXT NOT NULL,                      -- path, page id, url
  title TEXT NOT NULL,
  location TEXT NOT NULL DEFAULT '',            -- pointer to the original (path or url)
  content_hash TEXT NOT NULL,
  ts TEXT NOT NULL,                             -- document date (mtime / last_edited)
  metadata TEXT NOT NULL DEFAULT '{}',
  ingested_at TEXT NOT NULL,
  UNIQUE (source, source_id)
);
CREATE TABLE chunks (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  document_id TEXT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  ord INTEGER NOT NULL,
  heading TEXT NOT NULL DEFAULT '',
  text TEXT NOT NULL
);
CREATE INDEX idx_chunks_doc ON chunks(document_id);
-- rowid = chunks.id (set explicitly on insert by knowledge/store.py)
CREATE VIRTUAL TABLE chunks_fts USING fts5(title, heading, text, tokenize='porter unicode61');
CREATE TABLE embeddings (                         -- optional; only filled when an embedder is configured
  chunk_id INTEGER PRIMARY KEY REFERENCES chunks(id) ON DELETE CASCADE,
  model TEXT NOT NULL,
  dim INTEGER NOT NULL,
  vector BLOB NOT NULL
);
CREATE TABLE ingest_state (
  source TEXT NOT NULL, key TEXT NOT NULL, watermark TEXT NOT NULL,
  PRIMARY KEY (source, key)
);

-- ---------- personal memory (written only by memory/service.py) ----------
CREATE TABLE memories (
  id TEXT PRIMARY KEY,
  kind TEXT NOT NULL,                           -- preference | fact | commitment | decision | note | thread
  content TEXT NOT NULL,
  norm TEXT NOT NULL,                           -- normalized content for duplicate detection
  subject TEXT NOT NULL DEFAULT '',             -- what it's about, for conflict detection
  scope TEXT NOT NULL DEFAULT 'global',
  status TEXT NOT NULL,                         -- active | proposed | superseded | forgotten | conflict | closed
  confidence REAL NOT NULL DEFAULT 0.7,
  pinned INTEGER NOT NULL DEFAULT 0,
  supersedes TEXT REFERENCES memories(id),
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  valid_until TEXT,
  last_recalled_at TEXT,
  recall_count INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX idx_memories_status ON memories(status, kind);
CREATE VIRTUAL TABLE memories_fts USING fts5(id UNINDEXED, content, subject, tokenize='porter unicode61');
CREATE TABLE memory_sources (
  memory_id TEXT NOT NULL REFERENCES memories(id) ON DELETE CASCADE,
  source_type TEXT NOT NULL,                    -- user | message | document | run | memory
  source_id TEXT NOT NULL,
  excerpt TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  PRIMARY KEY (memory_id, source_type, source_id)
);

-- ---------- skills (versioned procedures) ----------
CREATE TABLE skills (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL UNIQUE,
  description TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE TABLE skill_versions (
  id TEXT PRIMARY KEY,
  skill_id TEXT NOT NULL REFERENCES skills(id) ON DELETE CASCADE,
  version INTEGER NOT NULL,
  body TEXT NOT NULL,                           -- markdown procedure
  tools TEXT NOT NULL DEFAULT '[]',
  approved INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL,
  UNIQUE (skill_id, version)
);

-- ---------- run records ----------
CREATE TABLE runs (
  id TEXT PRIMARY KEY,
  kind TEXT NOT NULL,                           -- research | chat | compare | eval
  goal TEXT NOT NULL,
  spec TEXT NOT NULL DEFAULT '',                -- approved spec markdown (edit surface)
  status TEXT NOT NULL,                         -- queued | running | blocked | awaiting_input | done | failed | canceled
  stage TEXT NOT NULL DEFAULT 'planning',       -- planning | researching | writing | verifying | final_report
  persona TEXT NOT NULL DEFAULT 'researcher',
  provider TEXT NOT NULL DEFAULT '',
  model TEXT NOT NULL DEFAULT '',
  workflow_version TEXT NOT NULL DEFAULT 'deep-research-v1',
  budget_tokens INTEGER NOT NULL DEFAULT 60000,
  tokens_used INTEGER NOT NULL DEFAULT 0,
  cost_usd REAL NOT NULL DEFAULT 0,
  repairs INTEGER NOT NULL DEFAULT 0,
  error TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  finished_at TEXT
);
CREATE TABLE tasks (
  id TEXT PRIMARY KEY,
  run_id TEXT NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
  role TEXT NOT NULL,                           -- director | researcher | writer | verifier
  title TEXT NOT NULL,
  input TEXT NOT NULL DEFAULT '{}',
  depends_on TEXT NOT NULL DEFAULT '[]',
  status TEXT NOT NULL,
  attempt INTEGER NOT NULL DEFAULT 0,
  lease_owner TEXT,
  lease_expires_at TEXT,
  heartbeat_at TEXT,
  output_artifact_id TEXT,
  question TEXT,
  answer TEXT,
  error TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX idx_tasks_run ON tasks(run_id);
CREATE INDEX idx_tasks_status ON tasks(status);
CREATE TABLE events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,         -- SSE event id; clients replay with Last-Event-ID
  run_id TEXT NOT NULL,
  task_id TEXT,
  type TEXT NOT NULL,                           -- stage | status | step | tool | source | question | artifact | error | done
  stage TEXT,
  message TEXT NOT NULL DEFAULT '',
  data TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL
);
CREATE INDEX idx_events_run ON events(run_id, id);
CREATE TABLE approvals (
  id TEXT PRIMARY KEY,
  run_id TEXT NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
  task_id TEXT,
  kind TEXT NOT NULL,                           -- spec | tool
  request TEXT NOT NULL DEFAULT '{}',
  decision TEXT,                                -- approved | rejected
  decided_at TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE artifacts (
  id TEXT PRIMARY KEY,
  run_id TEXT,
  task_id TEXT,
  kind TEXT NOT NULL,                           -- spec | evidence | report | verification | manifest | html
  title TEXT NOT NULL DEFAULT '',
  path TEXT NOT NULL,                           -- relative to data_dir
  mime TEXT NOT NULL DEFAULT 'application/json',
  content_hash TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX idx_artifacts_run ON artifacts(run_id);
CREATE TABLE checkpoints (
  task_id TEXT PRIMARY KEY REFERENCES tasks(id) ON DELETE CASCADE,
  step INTEGER NOT NULL,
  state TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE idempotency (
  key TEXT PRIMARY KEY,
  result TEXT NOT NULL,
  created_at TEXT NOT NULL
);

-- ---------- tools ----------
CREATE TABLE calendar_events (
  id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  start TEXT NOT NULL,
  end TEXT NOT NULL,
  location TEXT NOT NULL DEFAULT '',
  notes TEXT NOT NULL DEFAULT '',
  source TEXT NOT NULL DEFAULT 'local',          -- local | google
  external_id TEXT,
  created_at TEXT NOT NULL
);

-- ---------- evals ----------
CREATE TABLE eval_runs (
  id TEXT PRIMARY KEY,
  label TEXT NOT NULL DEFAULT '',
  provider TEXT NOT NULL DEFAULT '',
  model TEXT NOT NULL DEFAULT '',
  summary TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL
);
CREATE TABLE eval_results (
  id TEXT PRIMARY KEY,
  eval_run_id TEXT NOT NULL REFERENCES eval_runs(id) ON DELETE CASCADE,
  case_id TEXT NOT NULL,
  area TEXT NOT NULL,
  passed INTEGER NOT NULL,
  score REAL NOT NULL,
  latency_ms INTEGER NOT NULL DEFAULT 0,
  tokens INTEGER NOT NULL DEFAULT 0,
  cost_usd REAL NOT NULL DEFAULT 0,
  detail TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL
);
