---
name: kb-research
description: KBOS research: start a background research run on a goal, or list recent runs
argument-hint: "<goal> | open"
allowed-tools: mcp__kbos__monitor
---

KBOS research: one stage, one job. Arguments: $ARGUMENTS
`open` → the screen `research` beside Claude (rules.md, rule 9).

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first.
- Layer 4: the goal.

## Process
- **Empty** → `mcp__kbos__monitor` with no run id.
- **A goal** → `mcp__kbos__dispatch` with it as `goal` (no spec: the director drafts one).

## Outputs
- The run id and status; if it bounced or waits for approval, what is missing in plain words.

## Gate (yours)
A drafted spec waits for the user: point to `/kb-board waiting`.
