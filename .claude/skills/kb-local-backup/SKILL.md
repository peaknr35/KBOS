---
name: kb-local-backup
description: "KBOS local backup: back up the code you wrote around KBOS (your own skills and plugins) to a private repo, and bring it back"
argument-hint: "(no arguments)"
allowed-tools: Glob, Read, Bash(git -C:*), Bash(gh auth status:*), Bash(gh repo:*), Bash(kbos plugins:*)
---

KBOS local backup: one stage, one job. Arguments: $ARGUMENTS

**What KBOS does here:** KBOS's own backups (`kbos backup restore-test`, `kbos store backup`) cover the database, not
code you wrote. A backup of your own code is a plain private git repo, built with you step by step.

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first (rule 11 covers `kbos` CLI steps).
- Layer 4: the user's own folders in the KBOS folder: skills under `.claude/skills/` that are not `kb-*`, their
  plugins under `app/plugins/`, anything else they point at.

## Process
1. **Read the machine first and say what you found** in one or two sentences. Is there already a backup folder or
   repo? Never guess the situation from what the user said.
2. **What I found: a table.** One row per item: where it is, what is in it (`12 .py · 4 .md · 1 .db`, counted from
   the real files), what it is. Show the full file list of any item on request, in full.
3. **Left out, said once:** memory, the database, notes, the wiki vault and workspaces never travel. Then a table
   of what is the user's but stays here and why: logins (`.env`, tokens, credential files), an item's own `.git`,
   caches.
4. **One question at a time** for anything surprising (a database inside a plugin: in, out, or code in and data
   kept here?). Any file or folder inside an item can stay on this machine.
5. **Where:** "Just on this machine, or also online in a private GitHub repo only you can see?" Its own question;
   one yes does not cover both. Sensitive content → machine-only is the safer call.
6. **Do it, on their answer:** copy the picked items into one backup folder they name, `git init` there, commit.
   Online: `gh repo create <name> --private --source <folder> --push`, then read it back
   (`gh repo view <name>`) before saying "backed up".
7. **Restore:** clone the repo, copy each item back where it lives. A place that already holds something is left
   alone and named. Logins are not in the backup: the user signs in again.

## Outputs
- Tables, not prose: what went, what stayed and why. After a restore: what came back and what didn't.

## Verify
"Backed up" is said only after the repo was read back from GitHub. Until then: "backed up on this machine, not
online yet".

## Gate (yours)
If you are about to copy a file that holds a password, key or token, stop and say so. Nothing goes online without
a yes. Nothing of theirs is deleted. No force-push, no rewritten history. Never guess what a file of theirs is
for: "I don't recognise this one; you'll know what it's for." The GitHub sign-in (`gh auth login`) is the one
command the user runs themselves.
