---
name: kb-loop
description: KBOS loop: a builder drafts, a different judge grades it against your bar, round after round until it passes
argument-hint: "<task> — done when <bar> | open"
allowed-tools: mcp__kbos__monitor
---

KBOS loop: one stage, one job. Arguments: $ARGUMENTS
`open` → the screen `loop` beside Claude (rules.md, rule 9).

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first.
- Layer 4: the task and the bar.

## Process
- **Empty** → the `open` step.
- **Text** → split into task and bar ("done when …", "until …"). No bar → ask for one in one line. Then `mcp__kbos__loop` with `task` and `done`.

## Outputs
- The run id; the final draft lands in the run's `files/final.md`.
