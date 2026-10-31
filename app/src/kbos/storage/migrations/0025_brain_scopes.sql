-- M40: a brain of brains. Every folder is a brain built like the big one, so every event (and insight) says which
-- brain it belongs to: `project:<name>` or `project:<name>/<sub/folder>`. NULL = the whole brain only (old events).
-- The index serves the prefix range a parent brain listens on (its own scope and everything below it).
-- Building it reads the events table once: on a big library, apply it while nothing else writes.
ALTER TABLE events ADD COLUMN scope TEXT;
CREATE INDEX IF NOT EXISTS idx_events_scope ON events(scope, id) WHERE scope IS NOT NULL;
ALTER TABLE insights ADD COLUMN scope TEXT;
