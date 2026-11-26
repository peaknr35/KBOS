---
name: kb-dream
description: "KBOS dream: the daily reconcile: consolidate, refresh the summary, and point out beliefs that went stale"
argument-hint: "(no arguments)"
allowed-tools: mcp__kbos__sleep, mcp__kbos__memory_review, mcp__kbos__recall, Bash(kbos summary:*), Bash(kbos memory:*)
---

KBOS dream: one stage, one job. Arguments: $ARGUMENTS

**What KBOS does here:** `sleep` never edits a memory. Changing or dropping one is always the user's call.

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first (rule 11 covers `kbos` CLI steps).
- Layer 4: `kbos summary show`; recent memories.

## Process
1. `kbos summary show`: the current focus as KBOS holds it.
2. `mcp__kbos__sleep`: consolidate now (links, tags, insights, claims).
3. `kbos summary rewrite`: KBOS rewrites the summary once a day. Lines that stopped being true move to the daily
   log. If the user edited the summary by hand, KBOS leaves it alone; say so.
4. **Reconcile, don't append.** `mcp__kbos__memory_review` plus a `mcp__kbos__recall` on this week's threads. For
   each older memory that recent work contradicts, show the old line and the new fact and propose one of:
   `kbos correct` (keeps the history), `kbos forget`, or `kbos memory resolve <keep> <drop>`.
   Judge by what the memory says, never by how old it is.

## Outputs
- The refreshed summary in a few lines, and the stale memories with ids and the change proposed for each.

## Gate (yours)
Run a correct, forget or resolve only on the user's yes for that memory. Never approve memories (rule 6).
