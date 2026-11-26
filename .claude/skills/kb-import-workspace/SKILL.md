---
name: kb-import-workspace
description: "KBOS import workspace: bring an existing repo or folder in as a KBOS workspace"
argument-hint: "<repo URL or local folder>"
allowed-tools: Bash(kbos workspace:*), Bash(kbos work-on:*), Bash(kbos secure:*), Bash(git clone:*)
---

KBOS import workspace: one stage, one job. Arguments: $ARGUMENTS

**What KBOS does here:** `kbos workspace add` registers the folder where it is and scans for secrets before each later
commit. It doesn't scan the history already there.

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first (rule 11 covers `kbos` CLI steps).
- Layer 4: the URL or folder in `$ARGUMENTS`.

## Process
1. **Get the folder.** A URL → ask where to put it, then `git clone <url> <folder>` on a yes. A local folder is
   used where it is; nothing is copied.
2. **Name it:** propose a lowercase-hyphen name, confirm in one question.
3. **Git or not** (always ask, never assume): code and writing keep git; an asset library (images, video) goes in
   with `--no-git`.
4. On the yes: `kbos workspace add <name> <folder> [--no-git]`.
5. `kbos secure audit <folder>` and pass on what it finds. Say plainly this is a check of the files with fixed
   rules, **not** a scan of the git history; never say the history is clean.
6. **A secret turns up → stop and say it first:** the file, and that the credential is compromised. The fix is:
   add it to `.gitignore`, take it out of the working tree, and the user rotates it. "I won't rotate it or rewrite
   history on my own."

## Outputs
- The name, the folder, git or not, and the audit result. On a decline: "the clone is at <folder> and it's yours
  to delete; I don't remove folders."

## Verify
`kbos work-on <name>` shows it.
