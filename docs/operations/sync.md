# Sync: keep your folders imported

## Choose folders
List them in `factory/config/settings.toml` (or give them to `kbos install`):
```toml
[[knowledge.sync]]
path = "C:/Users/you/Documents"

[[knowledge.sync]]
path = "D:/archive"
collection = "reference"     # optional; default = auto
```
Related settings in `[knowledge]`: `sync_exclude` (folder names never entered), `github_owners` (your GitHub
names, so other people's clones count as reference), `code_budget_per_project`, `project_containers`
([concepts/knowledge.md](../concepts/knowledge.md)).

## Run it
```bash
kbos sync --plan     # dry run: per folder, what would be imported, what's skipped and why. Writes nothing
kbos sync            # import; later runs only touch new or changed files (no model cost)
```
Double-clicking `SYNC.bat` does the same and appends to `data/logs/sync.log`.

## Every night
Windows (run once in a terminal; adjust the path):
```bash
schtasks /create /tn "KBOS nightly sync" /tr "\"C:\path\to\KBOS\SYNC.bat\"" /sc daily /st 02:00
```
Run it now: `schtasks /run /tn "KBOS nightly sync"`. Remove it: `schtasks /delete /tn "KBOS nightly sync"`.
macOS/Linux (crontab -e): `0 2 * * * cd /path/to/KBOS && .venv/bin/kbos sync >> data/logs/sync.log 2>&1`.
`kbos doctor` reports whether the task exists.

## Background jobs
Imports, syncs, wiki builds, sleep and embedding all run as **jobs**, one at a time (`data/job.lock`), so they never
fight over the database. While one runs, the dashboard shows a pill at the top of every screen; the Jobs screen
(and `GET /api/jobs`, or the MCP `jobs` tool) shows progress, the current file and an ETA. A second job waits
its turn, and leaves a note while it waits: a long wiki build sees the note, finishes the sources it started,
steps aside, and carries on after the other job, so the nightly sync runs on time. Asking questions, MCP and the dashboard keep working during a sync.

## Very large drives
Planning a drive with a million files takes a while the first time (progress shows "planning: N folders, M files
scanned"). Later plans re-read only folders that changed since the last one (listings are kept in `data/plan-cache/`).
A file edited in place keeps its folder's time, so its size in the plan can be stale; `kbos sync --full` re-reads every folder.
Speed it up with `sync_exclude` for folders you never want (games, app installs, media libraries).
