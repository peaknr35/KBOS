-- M67: stages that go stale. Each artifact records the inputs it was made from (artifact id + content hash at that time).
-- When a newer artifact replaces one (a rerun of the same task, or a rewrite that names the task it replaces), the old
-- one gets superseded_by and everything made from it is marked stale. Nothing is deleted or rerun automatically.
ALTER TABLE artifacts ADD COLUMN inputs TEXT NOT NULL DEFAULT '[]';        -- JSON [{id, content_hash}]
ALTER TABLE artifacts ADD COLUMN stale_reason TEXT NOT NULL DEFAULT '';    -- why it may no longer match its inputs
ALTER TABLE artifacts ADD COLUMN superseded_by TEXT;                       -- the artifact that replaced it
CREATE INDEX IF NOT EXISTS idx_artifacts_task ON artifacts(task_id, created_at);
