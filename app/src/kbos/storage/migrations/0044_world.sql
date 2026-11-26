-- M73 part 2: the people in your work, their organisations, meetings, and what's owed (both ways).
-- Each company is its own KBOS workspace with its own database, so these tables never mix two companies' people.
-- Every CHECK list below is written from app/src/kbos/world/vocab.py; a test fails when they disagree.
-- Writes go through world/store.py: the owner's own words write directly, anything else becomes a world_proposals row.
CREATE TABLE IF NOT EXISTS world_orgs (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL UNIQUE COLLATE NOCASE,
  relation TEXT NOT NULL DEFAULT 'other' CHECK (relation IN ('client','supplier','partner','employer','other')),
  note TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS world_people (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL COLLATE NOCASE,
  org_id TEXT REFERENCES world_orgs(id) ON DELETE SET NULL,
  role TEXT NOT NULL DEFAULT '',
  note TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_world_people_name ON world_people(name);

-- other names the owner uses for the same person ("Sam" for "Samantha Reyes")
CREATE TABLE IF NOT EXISTS world_aliases (
  person_id TEXT NOT NULL REFERENCES world_people(id) ON DELETE CASCADE,
  alias TEXT NOT NULL COLLATE NOCASE,
  PRIMARY KEY (person_id, alias)
);
CREATE INDEX IF NOT EXISTS idx_world_aliases_alias ON world_aliases(alias);

CREATE TABLE IF NOT EXISTS world_identifiers (
  person_id TEXT NOT NULL REFERENCES world_people(id) ON DELETE CASCADE,
  kind TEXT NOT NULL CHECK (kind IN ('email','phone','handle')),
  value TEXT NOT NULL COLLATE NOCASE,
  UNIQUE (kind, value)
);

CREATE TABLE IF NOT EXISTS world_meetings (
  id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  held_on TEXT NOT NULL,                       -- date (or date and time) it happened
  kind TEXT NOT NULL DEFAULT 'meeting' CHECK (kind IN ('call','meeting','message','other')),
  source_ref TEXT NOT NULL DEFAULT '',         -- where it came from (a document id, a calendar event), never its text
  note TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_world_meetings_held ON world_meetings(held_on);

CREATE TABLE IF NOT EXISTS world_meeting_people (
  meeting_id TEXT NOT NULL REFERENCES world_meetings(id) ON DELETE CASCADE,
  person_id TEXT NOT NULL REFERENCES world_people(id) ON DELETE CASCADE,
  PRIMARY KEY (meeting_id, person_id)
);

-- what's owed: direction 'me' = the owner owes it, 'them' = the person owes the owner.
-- A commitment memory with a due date links here by memory_id (one row per memory), so there is no second to-do list.
CREATE TABLE IF NOT EXISTS world_actions (
  id TEXT PRIMARY KEY,
  title TEXT NOT NULL,
  direction TEXT NOT NULL DEFAULT 'me' CHECK (direction IN ('me','them')),
  person_id TEXT REFERENCES world_people(id) ON DELETE SET NULL,
  org_id TEXT REFERENCES world_orgs(id) ON DELETE SET NULL,
  meeting_id TEXT REFERENCES world_meetings(id) ON DELETE SET NULL,
  memory_id TEXT UNIQUE REFERENCES memories(id) ON DELETE SET NULL,
  due_on TEXT,
  status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','done','dropped')),
  source TEXT NOT NULL DEFAULT 'owner' CHECK (source IN ('owner','email','calendar','transcript','ai','import','memory')),
  created_at TEXT NOT NULL,
  closed_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_world_actions_open ON world_actions(status, due_on);
CREATE INDEX IF NOT EXISTS idx_world_actions_person ON world_actions(person_id, status);

CREATE TABLE IF NOT EXISTS world_interactions (
  id TEXT PRIMARY KEY,
  person_id TEXT NOT NULL REFERENCES world_people(id) ON DELETE CASCADE,
  kind TEXT NOT NULL DEFAULT 'note' CHECK (kind IN ('met','call','email','message','note')),
  happened_at TEXT NOT NULL,
  summary TEXT NOT NULL DEFAULT '',
  source_ref TEXT NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_world_interactions_person ON world_interactions(person_id, happened_at);

-- anything about a real person that didn't come from the owner waits here for a yes (P1, P7)
CREATE TABLE IF NOT EXISTS world_proposals (
  id TEXT PRIMARY KEY,
  kind TEXT NOT NULL CHECK (kind IN ('new_person','change_person','same_person','new_action','new_meeting')),
  payload TEXT NOT NULL DEFAULT '{}',          -- JSON: what would be written
  why TEXT NOT NULL DEFAULT '',
  source TEXT NOT NULL CHECK (source IN ('owner','email','calendar','transcript','ai','import','memory')),
  source_ref TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','accepted','rejected')),
  result_id TEXT,                              -- what accepting it created or changed
  created_at TEXT NOT NULL,
  decided_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_world_proposals_status ON world_proposals(status, created_at);
