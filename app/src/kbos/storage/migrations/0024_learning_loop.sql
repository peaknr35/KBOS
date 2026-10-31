-- M38: the learning loop's last two steps. Skills promoted from repeated success (the skill body stays in
-- skill_versions; this keeps where it came from and how it's used), and the owner model: a picture of you that only
-- changes through proposals you approve, each citing its evidence. The change log is append-only.
CREATE TABLE IF NOT EXISTS skill_promotions (
  skill_id TEXT PRIMARY KEY REFERENCES skills(id) ON DELETE CASCADE,
  shape TEXT NOT NULL UNIQUE,                  -- what the work had in common: team:<key> or <deliverable>:<terms>
  from_runs TEXT NOT NULL DEFAULT '[]',        -- JSON: the independent passed runs that earned it
  status TEXT NOT NULL DEFAULT 'proposed',     -- proposed | active | retired
  uses INTEGER NOT NULL DEFAULT 0,
  last_used_at TEXT,
  created_at TEXT NOT NULL,
  decided_at TEXT
);

CREATE TABLE IF NOT EXISTS owner_model_changes (
  id TEXT PRIMARY KEY,
  section TEXT NOT NULL,                       -- preferences | voice | standing_decisions | checks
  action TEXT NOT NULL DEFAULT 'add',          -- add | remove
  text TEXT NOT NULL,
  evidence TEXT NOT NULL DEFAULT '[]',         -- JSON: memory / decision / card / run ids, never empty
  status TEXT NOT NULL DEFAULT 'proposed',     -- proposed | approved | rejected
  proposed_at TEXT NOT NULL,
  decided_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_owner_model ON owner_model_changes(status, section);
CREATE TRIGGER IF NOT EXISTS owner_model_append_only BEFORE DELETE ON owner_model_changes
BEGIN SELECT RAISE(ABORT, 'the owner model change log is append-only'); END;
