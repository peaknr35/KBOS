---
id: M15
title: Telegram file storage + backups
status: review
updated: 2026-10-25
---
# M15 — Telegram file storage + backups

## Goal
Large files and encrypted database backups can live in a private Telegram channel you own, so KBOS has free
off-machine storage without a cloud account. Files upload, list, download and back up from the Files screen.

## Deliverables
- `app/src/kbos/storage_remote/` (store, telegram client, encryption, archive, backup scheduler)
- `/api/files*`, Files screen (`app/web/src/screens/Files.tsx`)
- guide: `docs/operations/telegram-storage.md`

## Acceptance test
`.venv/Scripts/python -m pytest -q quality/tests/unit/system/test_storage_remote.py`; with `TELEGRAM_*` keys in `.env`,
upload a file on the Files screen and download it back.

## Human check
Owner runs the acceptance test (or reads its output) and sets `status: done`.
