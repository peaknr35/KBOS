---
name: kb-bootstrap
description: "KBOS bootstrap: move an old KBOS folder into this fresh one without losing anything (the old folder is only read)"
argument-hint: "[path to the old KBOS folder]"
allowed-tools: Bash(kbos doctor:*), Bash(kbos backup:*), Bash(git -C:*), mcp__kbos__recall
---

KBOS bootstrap: one stage, one job. Arguments: $ARGUMENTS

**What KBOS does here:** KBOS has no migration tool. Moving an install is a plain file copy the user approves, then
KBOS's own checks (`kbos doctor`, `kbos backup restore-test`).

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first (rule 11 covers `kbos` CLI steps).
- Layer 4: the old folder's path; this folder.

## Process
1. **Ask one thing:** the full path to the OLD KBOS folder. Ask them to close any KBOS window running on it first
   (an open database can't be copied cleanly).
2. **Preview, no writes.** Check the old folder holds `data/`, `.env` and `settings.toml`; list what is there with
   sizes. Never print `.env`. Stop and say why if the path is this folder, or has no `data/`.
3. **A brain already here?** If this folder's `data/` already holds a real database, stop. Say so, change nothing,
   and let the user decide. Never merge two databases and never overwrite one.
4. **On their yes, copy** `data/`, `.env`, `settings.toml` and their wiki vault folder (if it lives inside the old
   folder) into this one. Copy only: the old folder is never changed, moved or deleted.
5. **A stuck update** (the old folder's `kbos update` refused over edited KBOS files): those edits stay in the old
   folder. List them (`git -C "<old>" status --short`) and offer `/kb-resolve`. Don't copy them over KBOS's files.

## Outputs
- What was copied (names and sizes), what was left behind and why, and the old folder's path as the safety net.

## Verify
`kbos doctor`, then `kbos backup restore-test`, then one `mcp__kbos__recall` for something they know is in there.
Say what you saw. The user restarts KBOS themselves (rule 1).

## Gate (yours)
The copy runs only on the user's yes. They keep the old folder until they have checked everything came across.
