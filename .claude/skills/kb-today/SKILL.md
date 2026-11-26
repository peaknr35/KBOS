---
name: kb-today
description: KBOS today: start-of-day briefing (focus, what waits on you, open threads, runs, calendar)
argument-hint: "[all] [open]"
allowed-tools: mcp__kbos__today
---

KBOS today: one stage, one job. Arguments: $ARGUMENTS
`open` → the screen `today` beside Claude (rules.md, rule 9).

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first.
- Layer 4: `mcp__kbos__today`.

## Process
Call `mcp__kbos__today` with `folder` (rules.md, rule 10; `all` → every project). Order: suggested focus, what waits on the user, blocked or running work, open threads, calendar. Only what the user should act on.

## Outputs
- The briefing in under 12 lines, ids kept.
