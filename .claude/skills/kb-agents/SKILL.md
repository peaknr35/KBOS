---
name: kb-agents
description: KBOS agents: list saved teams, or run a team on a goal
argument-hint: "[<team> <vars>] | open"
allowed-tools: mcp__kbos__monitor
---

KBOS agents: one stage, one job. Arguments: $ARGUMENTS
`open` → the screen `agents` beside Claude (rules.md, rule 9).

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first.
- Layer 4: the team name and vars.

## Process
- **Empty** → `mcp__kbos__team_run` with an empty `team` (lists teams and their vars).
- **`<team> <vars>`** → `mcp__kbos__team_run` (vars as `key=value; key=value`).

## Outputs
- The team list, or the run id (files land in the run's Files).
