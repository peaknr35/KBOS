-- 0005: memory governance (trust, claims, releases) + the brain's learned structure (synapses, insights).
-- Raw memories never change here: claims/insights/synapses are a separate layer built on top (memory/claims.py, neuro/).

-- who wrote a memory decides how much it is trusted: you = high, KBOS/Claude/lessons = medium, AI workers/documents = low
ALTER TABLE memories ADD COLUMN trust TEXT NOT NULL DEFAULT 'high';
ALTER TABLE memories ADD COLUMN tags TEXT NOT NULL DEFAULT '';        -- sleep auto-tags (never edits content)
ALTER TABLE memories ADD COLUMN project TEXT NOT NULL DEFAULT '';     -- same labels as documents.project

-- synapses: memories that belong together ("fire together, wire together"); a < b
CREATE TABLE associations (
  a TEXT NOT NULL REFERENCES memories(id) ON DELETE CASCADE,
  b TEXT NOT NULL REFERENCES memories(id) ON DELETE CASCADE,
  weight REAL NOT NULL,
  reason TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  PRIMARY KEY (a, b)
);
CREATE INDEX idx_associations_b ON associations(b);

-- insights written by sleep consolidation: link | duplicate | theme | stale | synthesis | conflict
CREATE TABLE insights (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  kind TEXT NOT NULL,
  title TEXT NOT NULL,
  body TEXT NOT NULL DEFAULT '',
  memory_ids TEXT NOT NULL DEFAULT '[]',
  fingerprint TEXT NOT NULL UNIQUE,
  status TEXT NOT NULL DEFAULT 'new',        -- new | seen | dismissed
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

-- claims: one statement that >= 2 independent memories agree on, citing them
CREATE TABLE claims (
  id TEXT PRIMARY KEY,
  statement TEXT NOT NULL,
  status TEXT NOT NULL,                      -- approved | needs_review | contradicted | rejected | superseded
  source_ids TEXT NOT NULL,                  -- JSON list of memory ids
  snapshot TEXT NOT NULL,                    -- hash of the sources' content when built
  min_trust TEXT NOT NULL,
  revision INTEGER NOT NULL DEFAULT 1,
  supersedes TEXT REFERENCES claims(id),
  reason TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX idx_claims_status ON claims(status);

-- releases: immutable, versioned snapshots of the approved claims; exactly one is active
CREATE TABLE releases (
  version INTEGER PRIMARY KEY,
  manifest TEXT NOT NULL,                    -- JSON [{id, statement, sources}]
  hash TEXT NOT NULL,
  note TEXT NOT NULL DEFAULT '',
  active INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);
