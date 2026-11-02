-- M66: claims keep their exceptions ("prefer local-first [3 sources] · exception: cloud for the Harbor demo"), and
-- per-project standing questions whose answers sleep re-checks when their sources change (you approve every refresh).
ALTER TABLE claims ADD COLUMN exceptions TEXT NOT NULL DEFAULT '[]';   -- JSON [{text, scope, source_id}]

CREATE TABLE IF NOT EXISTS standing_questions (
  id TEXT PRIMARY KEY,
  scope TEXT NOT NULL,                 -- global | project:<name> | client:<name>
  question TEXT NOT NULL,
  answer TEXT NOT NULL DEFAULT '',     -- the approved answer (only you approve it)
  sources TEXT NOT NULL DEFAULT '[]',  -- JSON memory / claim / decision ids behind the approved answer
  basis_hash TEXT NOT NULL DEFAULT '', -- the sources' ids + versions when it was approved: changes mean "re-check"
  status TEXT NOT NULL DEFAULT 'new',  -- new | current | stale | proposed
  proposed_answer TEXT NOT NULL DEFAULT '',
  proposed_sources TEXT NOT NULL DEFAULT '[]',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_standing_scope ON standing_questions(scope, status);
