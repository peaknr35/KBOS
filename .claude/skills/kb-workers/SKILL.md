---
name: kb-workers
description: KBOS workers: questions and approvals waiting on you, and what agents are working on
argument-hint: "[open]"
allowed-tools: mcp__kbos__questions, mcp__kbos__monitor
---

KBOS workers: one stage, one job. Arguments: $ARGUMENTS
`open` → the screen `workers` beside Claude (rules.md, rule 9).

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first.
- Layer 4: `mcp__kbos__questions`, `mcp__kbos__monitor`.

## Process
Call `mcp__kbos__questions`, then `mcp__kbos__monitor` with no run id.

## Outputs
- What needs the user first (run id, the question or draft), then what is running.

## Gate (yours)
Answers and approvals are the user's: offer `/kb-board approve|edit <run>`, never answer for them.
