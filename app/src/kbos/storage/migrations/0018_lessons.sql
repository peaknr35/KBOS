-- M27: saved lessons and objectives (memory/lessons.py). A lesson is a standing rule from the owner for the agents in
-- its scope; KBOS may *propose* one (status 'proposed'), which is never used until the owner approves it.
-- notify_sent: what was already pushed to the owner's phone (notify/), so each alert goes once.
CREATE TABLE IF NOT EXISTS lessons (
  id TEXT PRIMARY KEY,
  kind TEXT NOT NULL DEFAULT 'lesson',          -- lesson | objective
  scope TEXT NOT NULL DEFAULT 'all',            -- all | role:<role> | team:<key> | specialist:<slug>
  text TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'active',        -- active | proposed | retired | done (objectives)
  source TEXT NOT NULL DEFAULT 'you',           -- you | revise | loop | verifier
  run_id TEXT,
  evidence TEXT,                                -- why KBOS proposed it (JSON), or NULL
  uses INTEGER NOT NULL DEFAULT 0,
  last_used TEXT,
  created_at TEXT NOT NULL,
  reviewed_at TEXT
);
CREATE INDEX IF NOT EXISTS lessons_status_scope ON lessons(kind, status, scope);

-- the same kind of issue seen across runs of one scope: when it reaches [lessons] propose_after, KBOS proposes a lesson
CREATE TABLE IF NOT EXISTS lesson_signals (
  fingerprint TEXT PRIMARY KEY,                 -- scope | issue type | its key words
  runs TEXT NOT NULL,                           -- JSON list of run ids
  examples TEXT NOT NULL,                       -- JSON list of the last few issue texts
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notify_sent (
  key TEXT PRIMARY KEY,                         -- e.g. task:<id>:approve_tool, run:<id>:done
  message_id INTEGER,
  chat TEXT,
  item TEXT,                                    -- JSON: what a button press or a reply needs to answer it
  sent_at TEXT NOT NULL,
  resolved_at TEXT
);
