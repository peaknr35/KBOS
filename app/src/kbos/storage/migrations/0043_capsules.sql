-- M68: context capsules. A capsule is saved context with an ID (ctx_XXXXXX) that another AI tool can load. It exists
-- only when you or an AI tool says "save this context"; nothing becomes a capsule by itself. Capsules never change:
-- an update is a new capsule whose parent_id is the old one, so the chain shows which model said what, and when.
-- Items are labelled you_said | ai_suggested | decision | constraint | open_question and stay out of recall and claims.
CREATE TABLE IF NOT EXISTS capsules (
  id TEXT PRIMARY KEY,                       -- ctx_ + 6 base32 characters
  title TEXT NOT NULL,
  scope TEXT NOT NULL DEFAULT 'global',      -- global | project:<name> | client:<name>
  parent_id TEXT,                            -- the snapshot this one continues (may be revoked or purged later)
  receipt_id TEXT,                           -- rcpt_… when it was saved from an answer's receipt
  source_tool TEXT NOT NULL DEFAULT '',      -- receipt | dashboard | cli | mcp:<client>
  model TEXT NOT NULL DEFAULT '',            -- the model that wrote the ai_suggested items
  items TEXT NOT NULL DEFAULT '[]',          -- JSON [{text, label, source}]
  files TEXT NOT NULL DEFAULT '[]',          -- JSON [{id, title, location}]: documents you chose, by reference
  status TEXT NOT NULL DEFAULT 'active',     -- active | revoked
  created_at TEXT NOT NULL,
  revoked_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_capsules_scope ON capsules(scope, status, created_at);
CREATE INDEX IF NOT EXISTS idx_capsules_parent ON capsules(parent_id);

-- A share: a read-only link to one capsule. Its time limit and "end it now" live in the M65 grants table
-- (scope capsule:<id>, level read); only the token's hash is stored.
CREATE TABLE IF NOT EXISTS capsule_shares (
  token_hash TEXT PRIMARY KEY,
  capsule_id TEXT NOT NULL,
  grant_id TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_capsule_shares_capsule ON capsule_shares(capsule_id);
