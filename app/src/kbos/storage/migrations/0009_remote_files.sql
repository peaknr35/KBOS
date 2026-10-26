-- M15 Telegram storage: index of files stored encrypted in the owner's private Telegram channel.
-- One row per stored file; its chunks (19 MiB each, AES-256-GCM) are a JSON list:
--   [{"i": 0, "message_id": 12, "file_id": "BQAC...", "nonce": "<b64>", "size": 19922944}, ...]
CREATE TABLE remote_files (
  id TEXT PRIMARY KEY,
  kind TEXT NOT NULL DEFAULT 'file',              -- file (manual upload) | run (archived data/runs/<id>/) | db_backup
  name TEXT NOT NULL,                             -- file name shown in the Files screen
  path TEXT NOT NULL DEFAULT '',                  -- where it came from (relative to data/ when inside it)
  ref TEXT,                                       -- run id for kind=run
  size INTEGER NOT NULL DEFAULT 0,                -- plaintext bytes
  sha256 TEXT NOT NULL DEFAULT '',                -- plaintext hash, checked on restore
  chunks TEXT NOT NULL DEFAULT '[]',
  channel TEXT NOT NULL DEFAULT '',
  local_state TEXT NOT NULL DEFAULT 'local',      -- local | evicted (local copy removed; restored on open)
  meta TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL
);
CREATE INDEX idx_remote_files_kind ON remote_files(kind, created_at);
CREATE INDEX idx_remote_files_ref ON remote_files(ref);
