-- 0014: the shared board (board/). People are humans or agents; cards move Inbox → Next → Doing → Waiting → Done.
-- A card tagged agent-ready and moved to Next becomes a run (run_id set once); its comments are the audit trail.
CREATE TABLE people (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL UNIQUE COLLATE NOCASE,
  kind TEXT NOT NULL DEFAULT 'human',           -- human | agent
  persona TEXT NOT NULL DEFAULT '',             -- agent: KBOS persona; '' = an external AI working over MCP
  contact TEXT NOT NULL DEFAULT '',             -- optional, for share links; never sent to a model
  role TEXT NOT NULL DEFAULT 'member',          -- owner | member | viewer
  token_hash TEXT,                              -- sha256 of a board-only token; the token itself is never stored
  active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL
);
CREATE UNIQUE INDEX idx_people_token ON people(token_hash) WHERE token_hash IS NOT NULL;
CREATE TABLE board_tasks (
  id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  brief TEXT NOT NULL DEFAULT '',
  done_when TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'inbox',         -- inbox | next | doing | waiting | done
  labels TEXT NOT NULL DEFAULT '[]',            -- JSON: agent-ready, waiting-on:<person>, waiting-external
  assignee_id TEXT REFERENCES people(id) ON DELETE SET NULL,
  created_by TEXT REFERENCES people(id) ON DELETE SET NULL,
  run_id TEXT,                                  -- set once at dispatch: a double move never starts two runs
  project TEXT NOT NULL DEFAULT '',
  due_on TEXT,
  position REAL NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  done_at TEXT
);
CREATE INDEX idx_board_status ON board_tasks(status, position);
CREATE INDEX idx_board_run ON board_tasks(run_id);
CREATE TABLE board_comments (
  id TEXT PRIMARY KEY,
  task_id TEXT NOT NULL REFERENCES board_tasks(id) ON DELETE CASCADE,
  author_id TEXT REFERENCES people(id) ON DELETE SET NULL,
  kind TEXT NOT NULL DEFAULT 'comment',         -- comment | status | result | system
  body TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX idx_board_comments ON board_comments(task_id, created_at);
