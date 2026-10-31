-- M48: voice. The task ledger (after "Jarvis: Coordination Deserves a Brain of Its Own", arXiv 2610.23804): a
-- versioned record of what you asked for by voice and what happened to it. A correction makes a new version; a
-- result from a replaced version is never acted on or spoken; `delivered` is the playback receipt.
CREATE TABLE task_ledger (
  id TEXT NOT NULL,                         -- the task, stable across versions
  version INTEGER NOT NULL,
  objective TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'live',      -- live | done | cancelled | replaced | failed
  kind TEXT NOT NULL DEFAULT 'answer',      -- answer (said now) | run (agents work it in the background)
  run_id TEXT,
  card_id TEXT,
  answer_id TEXT,                           -- for spoken feedback on a quick answer
  result TEXT NOT NULL DEFAULT '',
  delivered INTEGER NOT NULL DEFAULT 0,     -- 1 = it played in full (playback receipt)
  delivered_at TEXT,
  channel TEXT NOT NULL DEFAULT 'web',      -- web | telegram | wake
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  PRIMARY KEY (id, version)
);
CREATE INDEX task_ledger_live ON task_ledger(status, updated_at);

-- One row per spoken turn: what was heard, what the controller decided, and why (audio itself is never stored
-- unless [voice] keep_audio).
CREATE TABLE voice_turns (
  id TEXT PRIMARY KEY,
  transcript TEXT NOT NULL,
  op TEXT NOT NULL,                         -- talk | new | refine | cancel | status | feedback | stop | none
  task_id TEXT,
  version INTEGER,
  decided_by TEXT NOT NULL DEFAULT 'rules', -- jev | model | rules
  reply TEXT NOT NULL DEFAULT '',
  channel TEXT NOT NULL DEFAULT 'web',
  created_at TEXT NOT NULL
);
