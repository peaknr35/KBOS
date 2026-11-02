-- This phone (M63): what came in from the iPhone (Shortcuts) and what KBOS suggests adding back on it.
CREATE TABLE IF NOT EXISTS phone_syncs (
  id TEXT PRIMARY KEY,
  kind TEXT NOT NULL,            -- capture | notes | reminders | events
  items INTEGER NOT NULL,
  at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_phone_syncs ON phone_syncs(kind, at);
CREATE TABLE IF NOT EXISTS phone_outbox (
  id TEXT PRIMARY KEY,
  kind TEXT NOT NULL,            -- reminder
  title TEXT NOT NULL,
  notes TEXT NOT NULL DEFAULT '',
  due TEXT,                      -- YYYY-MM-DD
  ref TEXT,                      -- the memory it came from
  status TEXT NOT NULL DEFAULT 'pending',   -- pending | added | skipped
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_phone_outbox_ref ON phone_outbox(kind, ref);
