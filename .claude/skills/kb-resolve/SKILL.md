---
name: kb-resolve
description: "KBOS resolve: give your own edits to KBOS's files a proper home so updates work again"
argument-hint: "(no arguments)"
allowed-tools: Bash(kbos update:*), Bash(kbos plugins:*), Bash(git status:*), Bash(git diff:*), Grep, Read
---

KBOS resolve: one stage, one job. Arguments: $ARGUMENTS

**What KBOS does here:** `kbos update` refuses when KBOS's own files have uncommitted edits and names them; its backup
keeps your versions; `kbos update --rollback` undoes the last update.

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first (rule 11 covers `kbos` CLI steps).
- Layer 4: `git status --short` in the KBOS folder; `kbos update --check`.

## Process
1. **Read the state.** No edited KBOS files → "Nothing's stuck." Stop.
2. **Group, don't dump.** Speak in kinds ("a note-taker you wired in, and one change to how KBOS runs"), never a
   file count.
3. **Classify each from its diff** (`git diff <file>`), by what it does, not where it sits:
   - **Adds a tool or source** that can stand alone → a plugin: `app/plugins/<name>/` with `manifest.json` and
     `plugin.py`. `kbos plugins` shows it on.
   - **A whole project** → its own workspace (`/kb-new-workspace`), work moved across.
   - **Changes how KBOS itself runs** → keep their version, show what it changed, and offer: rebuild it the
     supported way with a plan (`/kb-plan`), or leave it saved.
   - **Unclear** → read it properly first. Never a guess dressed as certainty.
4. **Save their version before the file goes back:** copy it to a folder they name. Putting a KBOS file back
   (`git checkout -- <file>`) runs only on a clear yes for that file.
5. **Dependents:** search the user's own skills and plugins for what you moved; repoint each, or say what still
   needs changing.

## Outputs
- Each change, where it now lives, and what is still saved for later.

## Verify
`kbos plugins` shows the plugin on; `kbos update --check` no longer complains. Say "it works" only after seeing it.

## Gate (yours)
Nothing of theirs is lost and nothing is deleted by hand. Never tell them to turn a guard off. Calm and plain:
KBOS did the safe thing first.
