"""Telegram storage: files chunked + AES-256-GCM encrypted into the owner's private channel. See storage_remote/CONTEXT.md."""

from .archive import archive_runs, backup_db, ensure_run_local, evict_runs, restore_file, store_for, sync_pass
from .crypto import DecryptError, generate_key
from .store import CHUNK_SIZE, REQUIRED, IntegrityError, RemoteStore, StorageDisabled, enabled, missing
from .telegram import TelegramClient, TelegramError

__all__ = ["CHUNK_SIZE", "REQUIRED", "DecryptError", "IntegrityError", "RemoteStore", "StorageDisabled", "TelegramClient",
           "TelegramError", "archive_runs", "backup_db", "enabled", "ensure_run_local", "evict_runs", "generate_key", "missing",
           "restore_file", "store_for", "sync_pass"]
