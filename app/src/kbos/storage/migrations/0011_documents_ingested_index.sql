-- 0011: the Knowledge screen lists the newest documents and the last import time. Without an index on ingested_at
-- both read every document row (15 s for MAX on 266k documents, and the list took over 10 minutes because it also
-- counted passages for every document). With it, both read the newest few index entries. Results are identical.
CREATE INDEX IF NOT EXISTS idx_documents_ingested ON documents(ingested_at);
