-- M56, round 2: two clocks and a history.
-- valid_from / valid_until say when a fact was true in the world; expired_at says when KBOS stopped holding it as
-- current (system time). So recall can answer both "where did I live in March" and "what did KBOS believe in March".
ALTER TABLE memories ADD COLUMN expired_at TEXT;
UPDATE memories SET expired_at = COALESCE(valid_until, updated_at) WHERE status = 'superseded' AND expired_at IS NULL;

-- Append-only history of every decision about a memory: who (actor), what (event), when, and the memory it relates
-- to (what it replaced, contradicts or was resolved against). Written only by memory/semantic/store.py, in the same
-- transaction as the change. A purge deletes a memory's events too, so a true delete stays true.
CREATE TABLE IF NOT EXISTS memory_events (
  id TEXT PRIMARY KEY,
  memory_id TEXT NOT NULL,
  event TEXT NOT NULL,          -- add | propose | conflict | supersede | approve | reject | resolve | correct | forget | trust
  related_id TEXT,              -- the memory it replaced, contradicts, or was resolved against
  actor TEXT NOT NULL,          -- who: user | message | claude | board | lesson | kbos | ...
  note TEXT NOT NULL DEFAULT '',
  at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_memory_events_memory ON memory_events(memory_id, at);
