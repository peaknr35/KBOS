-- 0002_collections: split knowledge into "main" (your own projects/notes) and "reference" (material kept for ideas
-- and upgrades: anything under an _archive/ or references/ folder). Search prefers main; see knowledge/CONTEXT.md.
ALTER TABLE documents ADD COLUMN collection TEXT NOT NULL DEFAULT 'main';
CREATE INDEX idx_documents_collection ON documents(collection);

-- Retag what is already imported (exact substring match on Windows "\" and POSIX "/" paths).
UPDATE documents SET collection = 'reference'
WHERE instr(lower(location), '\_archive\') > 0 OR instr(lower(location), '/_archive/') > 0
   OR instr(lower(location), '\references\') > 0 OR instr(lower(location), '/references/') > 0
   OR instr(lower(location), '\reference\') > 0 OR instr(lower(location), '/reference/') > 0;
