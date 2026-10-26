-- 0010: fast search on big libraries. Ranking reads every passage that matches any query word; each match is joined to
-- its document (to filter by collection/source). Without these, every join reads a full `chunks` row (passage text
-- included) from a multi-GB file: ~27k random disk reads for a 3-word question on 1M passages, minutes on a cold disk.
-- These covering indexes hold just the join columns (~35 MB per million passages), so the join reads them instead.
-- Results are identical; only the access path changes (knowledge/search.py `_ranked`).
CREATE INDEX IF NOT EXISTS idx_chunks_search ON chunks(id, document_id);
CREATE INDEX IF NOT EXISTS idx_documents_search ON documents(id, collection, source);
