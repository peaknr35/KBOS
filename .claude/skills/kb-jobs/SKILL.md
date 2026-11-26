---
name: kb-jobs
description: KBOS jobs and runs: what is running, one run's steps, or change a run's direction by its id
argument-hint: "[run-id] [new direction] | open"
allowed-tools: mcp__kbos__jobs, mcp__kbos__monitor, mcp__kbos__board
---

KBOS jobs: one stage, one job. Arguments: $ARGUMENTS
`open` → the screen `jobs` beside Claude (rules.md, rule 9).

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first.
- Layer 4: `$ARGUMENTS`; the run from `mcp__kbos__monitor`.

## Process
- **Empty** → `mcp__kbos__jobs` (24 h) and `mcp__kbos__monitor` with no run id: running first with progress,
  then the latest finished.
- **A run id** → `mcp__kbos__monitor` with `run_id`: tasks, latest steps, the run's files folder.
- **A run id + text** (change direction) → find that run's card (`mcp__kbos__board`) and `mcp__kbos__board_comment`
  on it, `author: "you"`. If the run waits on a question, `mcp__kbos__answer` with the text instead. No card and no
  question → say so, and offer `/kb-board <title — context>` to restart it as a card with the new direction.

## Outputs
- Ids, status, progress; for one run, where its files are (`data/runs/<run-id>/`).

## Verify
After a redirect, read the run back with `monitor` and confirm the comment or answer arrived.
