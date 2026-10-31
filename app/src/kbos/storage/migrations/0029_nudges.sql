-- M47: KBOS speaks up on its own (proactive/). One row per thing it said or will say; the fingerprint makes sure
-- nothing is said twice. Statuses: new (not delivered yet) · held (waits for the next digest) · shown · done ·
-- later (snoozed until snooze_until) · dismissed (you said "less of this", or it expired).
CREATE TABLE nudges (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  kind TEXT NOT NULL,                       -- promise | waiting | meeting | pattern | digest
  title TEXT NOT NULL,
  body TEXT NOT NULL DEFAULT '',
  urgent INTEGER NOT NULL DEFAULT 0,
  due_at TEXT,
  action TEXT NOT NULL DEFAULT '{}',        -- {"type", "label", "tier", ...}: what "Do it" does
  source TEXT NOT NULL DEFAULT '',          -- what it is about: memory:<id>, card:<id>, insight:<id>, event:<id>, topic:<word>
  fingerprint TEXT NOT NULL UNIQUE,
  status TEXT NOT NULL DEFAULT 'new',
  score REAL NOT NULL DEFAULT 0,
  channels TEXT NOT NULL DEFAULT '[]',      -- where it went: home, telegram, browser, digest
  telegram_id INTEGER,
  shown_at TEXT,
  snooze_until TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX nudges_status ON nudges(status, created_at);

-- What you taught it about nudges: weight per kind ("less of this" lowers it, acting raises it) and standing
-- permissions per action ("always" / "never"), so a low-tier action asks once.
CREATE TABLE nudge_prefs (
  key TEXT PRIMARY KEY,                     -- kind:<kind> or allow:<action key>
  weight REAL NOT NULL DEFAULT 1.0,
  decision TEXT NOT NULL DEFAULT 'ask',     -- ask | always | never (allow:* keys)
  updated_at TEXT NOT NULL
);

-- A promise's due date, read from its text when it's stored (proactive/dates.py). Kept apart from valid_until,
-- which would hide an overdue promise from recall.
ALTER TABLE memories ADD COLUMN due_on TEXT;
