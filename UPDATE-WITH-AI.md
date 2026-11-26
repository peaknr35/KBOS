# UPDATE-WITH-AI — updating KBOS safely (for any coding agent)

You are an AI coding agent (Claude Code, Codex, Cursor, Gemini, …). The user wants their KBOS moved to a newer
version on Windows, macOS or Linux. `kbos update` does all of this for them. Use it, and use these steps only when
it can't run or the user asks you to do it by hand. They may not be technical: explain each step in one plain
sentence.

## The three rules
1. **Back up before you change anything**, and confirm the backup exists.
2. **Never read, overwrite or delete the preserve set** (below). When unsure, leave it alone.
3. **Ask before anything risky**: overwriting code they edited, restoring a database copy, deleting a backup.

## Preserve set (never touch)
`data/` (their library, database, runs, wiki vault), `KB OS/`, `.env` (keys), `factory/config/settings.toml`,
`references-private/`, `.venv/`, `app/web/node_modules/`, `.git/`, `.claude/`.

## The easy way
```
kbos update --check            # what's installed, what's available, what changed (changes nothing)
kbos update                    # from the git remote; or: kbos update --from <folder or .zip of a newer KBOS>
kbos up --restart              # load the new version (database changes apply on this start)
kbos update --rollback         # if something is wrong
```
Tell the user what `--check` printed (the CHANGELOG entries) before you run the update.

## By hand (only if `kbos update` can't run)
1. **Versions.** Read `VERSION` here and in the new copy. Same or older → stop and say so.
2. **Back up.**
   - `git tag pre-update-<version>-<date>` when it's a git checkout.
   - Copy each file you'll overwrite into `data/updates/<date>/code/`.
   - `git diff HEAD > data/updates/<date>/my-edits.patch` when they have uncommitted edits.
   - Copy the database with `sqlite3 data/kbos.sqlite "VACUUM INTO 'data/updates/<date>/kbos.sqlite'"`, which needs
     free disk about the size of the database.
3. **Apply.**
   - Git: `git pull --ff-only`. If it refuses because of their edits, stop and ask.
   - Folder or zip: copy every file except the preserve set over this folder.
4. **Reinstall.** `uv pip install -e .` (or `pip install -e .`) inside `.venv`. Then, if `app/web/` changed:
   `cd app/web && npm ci && npm run build`.
5. **Verify.** `kbos doctor`, then `kbos up --restart`, and open the dashboard.
6. **Report.** Summarise the new `changelog/CHANGELOG.md` entries in plain words.

## Rolling back
- **Git:** `git reset --keep <the pre-update tag>`.
- **Otherwise:** copy the files back from `data/updates/<date>/code/`.
- **Database:** restore the copy only if the user agrees, because anything they did since the update is lost. Then
  `kbos up --restart`.
