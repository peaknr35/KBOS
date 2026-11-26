# storage_remote/ — Telegram storage (M15)

## Purpose
Keep files off-machine for free: split into 19 MiB chunks, encrypt each with AES-256-GCM, post them to the owner's
private Telegram channel via the Bot API, index them in SQLite (`remote_files`, migration `0009`), and get them back
byte-identical. On top of that, as visible Jobs: archive finished runs, nightly DB snapshot (keep 30), evict local
copies of archived runs older than 7 days (restored transparently when an artifact of the run is opened).
Setup + caveats: `docs/operations/telegram-storage.md`.

## File map
| File | Owns |
|---|---|
| `crypto.py` | Master key (`KBOS_STORAGE_KEY`, base64 32 bytes), `encrypt_chunk`/`decrypt_chunk` (blob = `KBOS1`+nonce+ct, AAD = file id + chunk index) |
| `telegram.py` | `TelegramClient`: sendDocument, getFile+download, deleteMessage, pin + pinned document; throttle (3 s between sends) + retry/backoff (429 `retry_after`, 5xx, network) |
| `store.py` | `RemoteStore`: upload file/bytes (resumable: a progress file remembers the chunks sent), restore (sha256 checked, atomic write; gzip snapshots unpack), list/status/forget, `pin_manifest`/`recover_db` (disaster recovery from .env alone); `missing()`/`enabled()` |
| `archive.py` | Jobs: `archive_runs`, `backup_db` (SQLite backup API → gzip snapshot in `data/backups/telegram-pending/`, kept until uploaded; only the snapshot takes the job slot, the upload is a non-exclusive job that resumes after a restart), `leftover_snapshots`/`remove_leftovers` (`kbos store cleanup`), `evict_runs`, `ensure_run_local`, `restore_file`, `sync_pass` |
| `scheduler.py` | `storage_loop`: one `sync_pass` every 10 min, started by `kbos up` (api/app.py lifespan) |

Entry points: CLI `kbos store init|status|upload|restore|backup|sync|recover`, API `api/routes_files.py` (`/api/files`),
dashboard `app/web/src/screens/Files.tsx`. Restore-on-open hook: `runtime/artifacts.py` `ArtifactStore.read`.

## Invariants
- Off (no network, no Jobs) until `.env` has `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHANNEL_ID`, `KBOS_STORAGE_KEY`.
- Secrets only via `config.secret()`. Never print or log the token or the key; errors never include Bot API URLs.
  `kbos store init` generates a *new* key and never shows an existing one.
- Plaintext never leaves the machine; captions carry only `kbos <file id> <i>/<n>`.
- A run folder is evicted only when its newest archive is at least as new as every file in it.

## Work here (the contract)
- **Load:** this file, then only the file(s) the change needs (the table above says which).
- **Skip:** `../api/`, `../board/`, `../brains/`, `../capsules/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Reproduce the behaviour in a test first, and see it fail.
    2. Change the one file; keep this folder's rules (above) true.
    3. Run Verify; update this guide if a file's job changed.
- **Outputs:** the changed code plus its test.
- **Human check:** The owner runs the verify command and tries the one behaviour that changed; it must do what the change said, and nothing else may differ.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/system/test_storage_remote.py` (Bot API mocked with httpx.MockTransport)
