-- 0015: board cards use every KBOS feature. What the card should produce (a run deliverable), which rubrics grade it,
-- where it came from (an insight, a decision, a run, WhatsApp), and the brain records it left behind.
ALTER TABLE board_tasks ADD COLUMN deliverable TEXT NOT NULL DEFAULT 'report';  -- report | brief | table | presentation | decision | recap
ALTER TABLE board_tasks ADD COLUMN rubrics TEXT NOT NULL DEFAULT '[]';          -- JSON: factory/rubrics/<name>.md
ALTER TABLE board_tasks ADD COLUMN origin TEXT NOT NULL DEFAULT '';             -- insight:<id> | decision:<id> | run:<id> | whatsapp | ''
ALTER TABLE board_tasks ADD COLUMN memory_id TEXT REFERENCES memories(id) ON DELETE SET NULL;   -- what Done taught the brain
ALTER TABLE board_tasks ADD COLUMN decision_id TEXT;                            -- a decision this card drafted or reviews
CREATE INDEX idx_board_origin ON board_tasks(origin);
