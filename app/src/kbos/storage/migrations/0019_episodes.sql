-- M29: the cognitive loop. Episodes are what happened (memory/episodic/): the attempt, what code observed, your feedback
-- in your words, and the agent's interpretation kept apart as a guess. Append-only: only `attribution` may be filled in
-- once, and `actions` may lose ids when a memory is purged.
CREATE TABLE IF NOT EXISTS episodes (
  id TEXT PRIMARY KEY,
  kind TEXT NOT NULL,                           -- answer | run | loop | council | revise
  task TEXT NOT NULL,                           -- the question or goal, as given
  ref TEXT,                                     -- message / run / loop id it is about
  scope TEXT NOT NULL DEFAULT 'global',
  actions TEXT NOT NULL DEFAULT '{}',           -- JSON: memory ids recalled + matched, evidence ids, cited ids, lesson ids, model
  outcome TEXT NOT NULL,                        -- good | bad | passed | failed | partial | unknown
  observed TEXT NOT NULL DEFAULT '{}',          -- JSON: what code saw (verifier verdict, judge scores, issues)
  feedback TEXT,                                -- your words, verbatim, never edited
  inference TEXT,                               -- the agent's interpretation: always a guess, never a fact
  attribution TEXT,                             -- which layer failed (metamemory/attribution.py), set once
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS episodes_kind ON episodes(kind, created_at);
CREATE INDEX IF NOT EXISTS episodes_ref ON episodes(ref);

CREATE TRIGGER IF NOT EXISTS episodes_append_only BEFORE UPDATE ON episodes
WHEN NEW.id IS NOT OLD.id OR NEW.kind IS NOT OLD.kind OR NEW.task IS NOT OLD.task OR NEW.ref IS NOT OLD.ref
  OR NEW.scope IS NOT OLD.scope OR NEW.outcome IS NOT OLD.outcome OR NEW.observed IS NOT OLD.observed
  OR NEW.feedback IS NOT OLD.feedback OR NEW.inference IS NOT OLD.inference OR NEW.created_at IS NOT OLD.created_at
  OR (OLD.attribution IS NOT NULL AND NEW.attribution IS NOT OLD.attribution)
BEGIN
  SELECT RAISE(ABORT, 'episodes are append-only');
END;

-- what an answer relied on, so feedback can teach the right memories (knowledge/answer.py)
ALTER TABLE messages ADD COLUMN trace TEXT;

-- outcome-gated learning (phase C): how often a memory helped or hurt an answer, and why it may be stale
ALTER TABLE memories ADD COLUMN helped INTEGER NOT NULL DEFAULT 0;
ALTER TABLE memories ADD COLUMN hurt INTEGER NOT NULL DEFAULT 0;
ALTER TABLE memories ADD COLUMN stale_reason TEXT;

-- lessons carry their evidence and a test (phase D)
ALTER TABLE lessons ADD COLUMN supporting_episodes TEXT NOT NULL DEFAULT '[]';
ALTER TABLE lessons ADD COLUMN counterevidence TEXT NOT NULL DEFAULT '[]';
ALTER TABLE lessons ADD COLUMN test TEXT;
ALTER TABLE lessons ADD COLUMN applies_when TEXT;
ALTER TABLE lessons ADD COLUMN exceptions TEXT;
ALTER TABLE lessons ADD COLUMN bad_streak INTEGER NOT NULL DEFAULT 0;
ALTER TABLE lesson_signals ADD COLUMN episodes TEXT NOT NULL DEFAULT '[]';   -- the episodes behind a recurring issue
