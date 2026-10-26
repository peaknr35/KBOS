-- 0003: look a file up by path alone, so re-imports can skip unchanged files without opening them.
CREATE INDEX IF NOT EXISTS idx_documents_source_id ON documents(source_id);
