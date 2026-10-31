-- M32: when a memory applies. valid_until existed since 0001 but nothing read it; recall now leaves out a memory
-- before its valid_from or after its valid_until (unless the question is about history) and says so in the trace.
ALTER TABLE memories ADD COLUMN valid_from TEXT;
