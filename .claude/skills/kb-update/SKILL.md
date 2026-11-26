---
name: kb-update
description: "KBOS update: update KBOS safely; your data, keys and settings are not touched"
argument-hint: "[check | rollback]"
allowed-tools: Bash(kbos update:*), Bash(kbos doctor:*)
---

KBOS update: one stage, one job. Arguments: $ARGUMENTS

**What KBOS does here:** when `kbos update` refuses over edited files, the road is `/kb-resolve`.

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first (rule 11 covers `kbos` CLI steps).
- Layer 4: `kbos update --check`.

## Process
1. `kbos update --check`: is there a newer version, and what changed. Up to date → say so and stop.
2. On the user's yes: `kbos update --yes` (it backs up first either way). From a folder or zip:
   `kbos update --from <path> --yes`.
3. Pass on what it prints, as written:
   - **Updated** → tell them to restart KBOS themselves (rule 1).
   - **A background job is writing** → wait until it finishes (`/kb-jobs`), then run it again.
   - **You have uncommitted edits to tracked files** → nothing changed. Offer `/kb-resolve`.
   - **Any other refusal** → nothing changed. Offer the one next step it names.
4. **Undo:** `kbos update --rollback` puts the last update back from its backup.

## Outputs
- The version before and after, or the refusal and its next step.

## Verify
`kbos doctor --quick` after an update.

## Gate (yours)
Never `git reset --hard`, `git clean` or a force-push by hand. `data/`, `.env` and `settings.toml` are never part
of an update.
