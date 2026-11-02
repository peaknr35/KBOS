-- M57: answers you signed off as the official one. Asked again, KBOS gives that answer (labelled as approved by you)
-- instead of searching again, until a document it cites changes: then it needs your re-check. Only a person
-- approves (CLI, dashboard, API); no agent, worker or MCP tool can.
CREATE TABLE IF NOT EXISTS approved_answers (
  id TEXT PRIMARY KEY,
  question TEXT NOT NULL,
  norm TEXT NOT NULL,                 -- the question's key terms, for matching another wording of it
  answer TEXT NOT NULL,
  citations TEXT NOT NULL DEFAULT '[]',
  doc_hashes TEXT NOT NULL DEFAULT '{}',   -- document_id -> content_hash when approved (changed = needs a re-check)
  status TEXT NOT NULL,               -- proposed | approved | retired
  approved_by TEXT,
  approved_at TEXT,
  created_at TEXT NOT NULL,
  from_answer_id TEXT
);
CREATE INDEX IF NOT EXISTS idx_approved_answers_status ON approved_answers(status);
