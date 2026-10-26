# Backups

## What's yours (back these up)
| Path | Holds |
|---|---|
| `data/` | the database (`kbos.sqlite`: knowledge, memories, runs, chats), uploaded sources, run artifacts, logs |
| `KB OS/` (or your `[wiki] dir`) | the wiki pages KBOS compiled |
| `.env` | your API keys and `KBOS_API_TOKEN` (and `KBOS_STORAGE_KEY` if you use Telegram storage) |
| `factory/config/settings.toml` | your settings and sync folders |

Everything else comes from the code repository and can be re-downloaded.

## Simple backup
Stop KBOS (close the `START.bat` window, or `kbos up --restart` later), then copy the four paths above to a backup
drive. Copying `kbos.sqlite` while KBOS is writing can give you a broken copy; a stopped app is always safe.

## Automatic off-machine backup
[telegram-storage.md](telegram-storage.md): an encrypted database snapshot every night (newest 30 kept), finished runs
archived, all in a private Telegram channel only you can read. Keep `KBOS_STORAGE_KEY` somewhere safe: without it the
backups can't be decrypted.

## Restore or move to a new computer
1. Get the code (clone the repo) and run `START.bat` / `./start.sh` once.
2. Stop it, put your `data/`, wiki folder, `.env` and `settings.toml` back in the same places.
3. Start again. Paths inside `[[knowledge.sync]]` may need updating if drive letters changed; `kbos doctor` checks the rest.
