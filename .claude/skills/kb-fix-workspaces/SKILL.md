---
name: kb-fix-workspaces
description: "KBOS fix workspaces: show everything wrong across your project folders and fix it with you"
argument-hint: "(no arguments)"
allowed-tools: Bash(kbos workspace:*), Bash(kbos work-on:*), Bash(git -C:*)
---

KBOS fix workspaces: one stage, one job. Arguments: $ARGUMENTS

**What KBOS does here:** the registry is a name and a folder (`kbos workspace list`). The checks below run here, one
project at a time.

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first (rule 11 covers `kbos` CLI steps).
- Layer 4: `kbos workspace list`, then `kbos work-on <name>` for each.

## Process
1. Read the picture, no writes: the list, each project's `work-on` output, `git -C <folder> status --short`.
2. Show the **full** list by project, in plain words. Loud and first: a secret in git, a folder that is gone.
   All fine → "All <n> projects are in shape." Stop.
3. Propose each, act only on the user's pick:
   | What's wrong | What I offer |
   |---|---|
   | A committed secret | It is compromised the moment it was committed. Add it to `.gitignore`, take it out of the working tree, and **you rotate it**. I won't rotate a credential or rewrite history. |
   | A registered project whose folder is gone | Restore it from backup, or `kbos workspace remove <name>`. |
   | A project folder KBOS doesn't know | `/kb-import-workspace`. |
   | Marked git but no repo (or the reverse) | `git init`, or register again with `--no-git`. |
   | Work sitting uncommitted or unpushed | `/kb-wrapup`. |
4. Re-run step 1 and show what is gone and what is left.

## Outputs
- Fixed, left, and the re-run as proof.

## Gate (yours)
Read-only until the user picks. Nothing outward without consent.
