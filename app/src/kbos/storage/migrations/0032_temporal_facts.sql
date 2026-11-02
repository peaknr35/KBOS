-- M56: temporal memory. A fact can name what it is about (predicate) and its value, so "I live in Berlin" replaces
-- "I live in Lisbon" instead of sitting beside it. A replaced memory now points forward (superseded_by) and closes
-- (valid_until = when it was replaced), so recall can answer "what was true on <date>". Nothing is deleted.
ALTER TABLE memories ADD COLUMN predicate TEXT;
ALTER TABLE memories ADD COLUMN value TEXT;
ALTER TABLE memories ADD COLUMN superseded_by TEXT;
CREATE INDEX IF NOT EXISTS idx_memories_predicate ON memories(predicate, scope);

-- Memories replaced before this migration: point them at their successor and close them on the day it arrived.
UPDATE memories SET superseded_by = (SELECT n.id FROM memories n WHERE n.supersedes = memories.id ORDER BY n.created_at LIMIT 1)
 WHERE status = 'superseded' AND superseded_by IS NULL;
UPDATE memories SET valid_until = (SELECT n.created_at FROM memories n WHERE n.id = memories.superseded_by)
 WHERE status = 'superseded' AND valid_until IS NULL AND superseded_by IS NOT NULL;
