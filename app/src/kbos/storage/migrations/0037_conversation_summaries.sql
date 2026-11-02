-- M59: a rolling summary of a conversation's older turns, so a long chat keeps its thread instead of forgetting
-- everything before the last 6 messages. Written by a cheap model after an answer, in the background; read as data.
CREATE TABLE IF NOT EXISTS conversation_summaries (
  conversation_id TEXT PRIMARY KEY,
  summary TEXT NOT NULL,
  upto TEXT NOT NULL,          -- created_at of the newest message folded into the summary
  updated_at TEXT NOT NULL
);
