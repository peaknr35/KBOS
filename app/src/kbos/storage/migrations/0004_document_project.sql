-- 0004: every document is labelled with the project it belongs to (the folder under a container like E:\ or Desktop).
-- Filled at import by knowledge.project_for(); existing rows are labelled by `kbos labels`.
ALTER TABLE documents ADD COLUMN project TEXT NOT NULL DEFAULT '';
CREATE INDEX idx_documents_project ON documents(project, ts);
