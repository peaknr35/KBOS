# Updating KBOS

KBOS has a version (`VERSION`, e.g. `2026.10.29`) and a list of what changed (`changelog/CHANGELOG.md`, newest first). An
update replaces the app's code only. Your library, keys and settings are never read or written.

## The short version
```
kbos update --check        # what you have, what's available, what changed (changes nothing)
kbos update                # back up, update, reinstall, rebuild, check
kbos up --restart          # load it (database changes apply on this start)
```
Something wrong? `kbos update --rollback`, then `kbos up --restart`.

## Where the update comes from
- **A git checkout** (you cloned KBOS): the remote's branch, with `git pull --ff-only`. Commit or stash your own edits
  first; the update stops rather than clash with them.
- **A folder or a .zip** of a newer KBOS: `kbos update --from ../KBOS-new` or `--from kbos-2026.11.02.zip`. Set
  `[updates] source` in `settings.toml` to make it the default.

## What it never touches
`data/` (database, runs, imports, backups), `KB OS/` (your wiki vault), `.env` and every other `.env*` file except
`.env.example`, `factory/config/settings.toml`, `references-private/`, `.venv/` and `app/web/node_modules/`.

If you edited KBOS's own code, put the change in a setting instead where you can. A code edit is saved in the backup
(`my-edits.patch`), but the new version replaces the file.

## What it does, in order
1. **Compares** `VERSION` here with the source, and shows the new `changelog/CHANGELOG.md` entries.
2. **Backs up** into `data/updates/<date-time>/`:
   - every file it's about to replace;
   - a patch of your uncommitted edits;
   - a git tag (`pre-update-…`);
   - a copy of the database (`VACUUM INTO`, about the size of your database; skipped with a warning when the disk is
     too full).
3. **Applies** the new files.
4. **Reinstalls** the Python package when its code changed, and rebuilds the dashboard when its code changed.
5. **Runs `kbos doctor`** and tells you to restart.

## When a sync or import is running
A big import holds the database's write lock for long stretches, so the new version can't apply its database
changes, and until it does, every screen that reads the database fails with "database is locked". `kbos update`
refuses to start while a job is running. If you restarted anyway, wait for the job to finish (Jobs screen, or
`kbos doctor`), then run `kbos up --restart` again.

## Rolling back
`kbos update --rollback` restores the code from the last backup:
- a git checkout goes back with `git reset --keep`, which won't drop your uncommitted edits;
- otherwise the saved files are copied back, and files the update added are removed.

If the update changed the database, rollback offers to restore the copy. Say no unless the old version won't start,
because anything you did after the update is lost.

## What's new
After an update, the Today screen shows the new CHANGELOG entries once. KBOS never checks for updates on its own
unless you set `[updates] check = true`. Then it checks the source at most once a day, and `/api/version` reports
whether a newer version exists.

## Doing it with an AI agent
Point Claude Code, Codex, Cursor or similar at [UPDATE-WITH-AI.md](../../UPDATE-WITH-AI.md): the same steps and rules.

## Releasing a version (maintainers)
Bump `VERSION` and `pyproject.toml` to today's date, write `changelog/<version>.md` (`## <version> — <title>`, for
users) from the unreleased entries it includes, remove those from `changelog/unreleased/`, run
`python ops/scripts/build_changelog.py`, and commit. (`changelog/CONTEXT.md` has the steps.) `ops/scripts/publish.py` carries all three to the public copy.
