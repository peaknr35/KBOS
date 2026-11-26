---
name: kb-digest
description: "KBOS digest: turn saved sessions into memory proposals and write today's log"
argument-hint: "(no arguments)"
allowed-tools: mcp__kbos__memory_review, Bash(kbos inbox:*), Bash(kbos log:*)
---

KBOS digest: one stage, one job. Arguments: $ARGUMENTS

**What KBOS does here:** sessions are saved by `kbos connect claude-code --capture`. `kbos inbox process` runs each of
the user's messages through the memory gate (source `session`, medium trust): new things become proposals, planted
instructions are refused, and every memory waits for the user's approval.

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first (rule 11 covers `kbos` CLI steps).
- Layer 4: `kbos inbox list`.

## Process
1. `kbos inbox list`. Nothing waiting → say so and stop. Run nothing else.
2. `kbos inbox process`: the saved sessions become proposals.
3. `mcp__kbos__memory_review`: show what now waits, grouped as Decisions, Lessons, Facts, Follow-ups. Where a
   later session reversed an earlier one, say which is the newer; never present the dropped plan as live.
4. `kbos log today`: writes today's Agent Daily Log to the vault.

## Outputs
- How many sessions were processed, the proposals with ids, and where the log was written.

## Gate (yours)
Never approve a memory (rule 6). The user approves in the dashboard or with `kbos memory approve <id>`.
