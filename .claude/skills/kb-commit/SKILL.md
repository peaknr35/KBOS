---
name: kb-commit
description: "KBOS commit: commit this change with explicit paths and a typed message"
argument-hint: "[what the commit is for]"
allowed-tools: Bash(git status:*), Bash(git diff:*), Bash(git add:*), Bash(git commit:*), Bash(git log:*)
---

KBOS commit: one stage, one job. Arguments: $ARGUMENTS

**What KBOS does here:** follow the commit style the repository already uses. KBOS adds no commit rules of its own
beyond the secret scan (`ops/scripts/scan_secrets.py`, and the pre-commit scan in registered workspaces).

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first (rule 11 covers `kbos` CLI steps).
- Layer 4: `git status` and `git diff HEAD`.

## Process
1. `git status` and `git diff HEAD`: see what changed.
2. Stage with explicit paths, only the files of this change. If another session is editing the same checkout,
   leave its files alone.
3. Never `git add -f` an ignored path. In the KBOS folder that means `data/`, the wiki vault, `.env`,
   `references-private/` and `_archive/` stay out of every commit.
4. In the KBOS folder: a changed folder has its `CONTEXT.md` updated and a note in `changelog/unreleased/`. If the
   commit finishes a milestone, set `status:` in its `history/milestones/M*/spec.md`.
5. One commit, one purpose. Message with a type tag (`feat`, `fix`, `docs`...) matching `git log` style.

## Outputs
- The commit hash, its message and the files in it. What was left uncommitted, and why.

## Gate (yours)
Commit only when the user asked. Never push from this command.
