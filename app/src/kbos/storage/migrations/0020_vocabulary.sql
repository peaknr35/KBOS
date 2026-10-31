-- M31: the business vocabulary (vocab/). A term is one official name (pref_label) with its synonyms, a type from
-- factory/config/vocabulary/types.yaml and a scope (global, client:<name>, project:<name>), like memories: one
-- client's terms never reach another's. Terms KBOS meets but can't place are 'proposed' until you approve them.
CREATE TABLE IF NOT EXISTS terms (
  id TEXT PRIMARY KEY,
  scope TEXT NOT NULL DEFAULT 'global',
  pref_label TEXT NOT NULL,
  norm TEXT NOT NULL,                          -- normalised pref_label: the identity within a scope
  alt_labels TEXT NOT NULL DEFAULT '[]',       -- JSON list of synonyms
  type TEXT NOT NULL DEFAULT 'concept',
  definition TEXT,
  broader TEXT NOT NULL DEFAULT '[]',          -- JSON list of term ids
  related TEXT NOT NULL DEFAULT '[]',          -- JSON list of term ids
  status TEXT NOT NULL DEFAULT 'active',       -- active | proposed | retired
  source TEXT NOT NULL DEFAULT 'you',          -- you | import | tagger
  schema_version INTEGER NOT NULL DEFAULT 1,   -- types.yaml version the term was made under (schema changes migrate terms)
  seen INTEGER NOT NULL DEFAULT 0,             -- documents a proposed term turned up in
  examples TEXT NOT NULL DEFAULT '[]',         -- JSON: why it was proposed [{document_id, title, sentence, why}]
  created_at TEXT NOT NULL,
  reviewed_at TEXT,
  UNIQUE (scope, norm)
);
CREATE INDEX IF NOT EXISTS terms_scope_status ON terms(scope, status);

-- every label (official name and synonyms) → its term, for resolving and tagging
CREATE TABLE IF NOT EXISTS term_labels (
  label TEXT NOT NULL,                         -- normalised
  term_id TEXT NOT NULL REFERENCES terms(id) ON DELETE CASCADE,
  scope TEXT NOT NULL,
  PRIMARY KEY (label, term_id)
);
CREATE INDEX IF NOT EXISTS term_labels_scope ON term_labels(scope, label);

-- a document (or wiki page) tagged with a term, or a named relationship between two terms that a document states
CREATE TABLE IF NOT EXISTS term_links (
  id INTEGER PRIMARY KEY,
  document_id TEXT NOT NULL DEFAULT '',        -- '' for a relationship from the glossary itself
  term_id TEXT NOT NULL REFERENCES terms(id) ON DELETE CASCADE,
  relation TEXT NOT NULL DEFAULT 'mentions',   -- mentions, or a key from relations.yaml
  target_id TEXT NOT NULL DEFAULT '',          -- the other term of a relationship ('' for mentions)
  provenance TEXT NOT NULL DEFAULT 'EXTRACTED', -- EXTRACTED (the label is in the text / you said it) | INFERRED (a model's pick)
  confidence REAL NOT NULL DEFAULT 1.0,
  passage TEXT,                                -- where it was seen (a short excerpt)
  created_at TEXT NOT NULL,
  UNIQUE (document_id, term_id, relation, target_id)
);
CREATE INDEX IF NOT EXISTS term_links_doc ON term_links(document_id);
CREATE INDEX IF NOT EXISTS term_links_term ON term_links(term_id);
