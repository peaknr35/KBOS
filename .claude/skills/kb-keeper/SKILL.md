---
name: kb-keeper
description: "KBOS keeper: your memory catch-up on demand, and the fix when memory falls behind"
argument-hint: "(no arguments)"
allowed-tools: mcp__kbos__today, mcp__kbos__memory_review, Bash(kbos inbox:*), Bash(kbos summary:*), Bash(kbos doctor:*)
---

KBOS keeper: one stage, one job. Arguments: $ARGUMENTS

**What KBOS does here:** a brief at the start of every session is the hook (`kbos connect claude-code --hook`): on or
off.

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first (rule 11 covers `kbos` CLI steps).
- Layer 4: `kbos inbox list`; `mcp__kbos__today`.

## Process
The user types `/kb-keeper` and nothing else. Pick the first case that fits:
1. **Work is waiting** (`kbos inbox list` shows saved sessions) → one line "catching your memory up now",
   `kbos inbox process`, then the brief.
2. **The brief:** `mcp__kbos__today` with `folder` (rule 10), `kbos summary show`, and how many memories wait in
   `mcp__kbos__memory_review`.
3. **Memory looks stuck** (the user says so, or step 1 or 2 fails) → `kbos doctor --quick`. Say each failing
   check in plain words with the fix it names. Never leave a diagnosis with no next step.
4. **Nothing new** → one light line. Never an empty frame.

## Outputs
- The brief in under 12 lines. Under it, only when true: "<n> memories wait for your review" or
  "/kb-fix-workspaces when you want to clear these".

## Gate (yours)
Never the plumbing words (inbox, queue, hook, ledger): say "your memory". Never imply the user broke something.
Never approve memories (rule 6).
