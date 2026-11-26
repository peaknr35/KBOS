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

## Prove a backup restores (monthly)
`kbos backup restore-test` copies the live database (SQLite's backup API: safe while KBOS runs; an encrypted database's
copy stays encrypted), opens the copy on its own, runs SQLite's quick check, reads every table, compares the main
tables' row counts with the live file, and times it. The copy is deleted unless you add `--keep`. The result goes to
`data/backups/restore-test-last.json`; `kbos doctor` warns when the last test failed, is over a month old, or never ran,
and when a copy in `data/backups` never finished (a start stopped mid-copy leaves a file that looks like a backup but
can't be opened: delete those by hand once you've checked).

## Recovery targets (RPO / RTO)
| | Target | Where it comes from |
|---|---|---|
| **RPO** (data you can lose) | 24 h with Telegram storage on (nightly encrypted snapshot); otherwise the age of your newest whole copy | `kbos backup restore-test` prints that age; doctor `restore tested` |
| **RTO** (time to be back) | under 30 min on the same machine for a 13 GB database | measured: the copy step took 13 min (775 s) for 12.8 GB on 2026-11-04, so putting a copy back fits the target; the full drill (quick check + reading every table, done while KBOS ran) took 2 h 11 min and is a monthly proof, not part of a restore |

Point-in-time recovery (replaying the write-ahead log to any minute) is not built: see the proposals in
[security-audit-2026-11.md](security-audit-2026-11.md).

## Restore runbook
1. **Stop KBOS** (close the `START.bat` window). Never copy a database over a running one.
2. **Pick the copy**: the newest whole copy in `data/backups/` (`kbos backup restore-test` lists the broken ones), or
   `kbos store recover --out data/restored/kbos-recovered.sqlite` for the newest Telegram snapshot.
3. **Keep the current file**: rename `data/kbos.sqlite` to `data/kbos-broken-<date>.sqlite` (and its `-wal`/`-shm`).
4. **Put the copy in place** as `data/kbos.sqlite`. An encrypted copy needs the same `KBOS_DB_KEY` in `.env`.
5. **Start** (`kbos up`). Pending migrations run, with their own pre-migrate copy first.
6. **Check**: `kbos doctor` (database, schema, integrity rows), then ask one question you know the answer to.
7. **Write down** the time it took next to the date in your notes: that's your real RTO.

## Restore or move to a new computer
1. Get the code (clone the repo) and run `START.bat` / `./start.sh` once.
2. Stop it, put your `data/`, wiki folder, `.env` and `settings.toml` back in the same places.
3. Start again. Paths inside `[[knowledge.sync]]` may need updating if drive letters changed; `kbos doctor` checks the rest.
