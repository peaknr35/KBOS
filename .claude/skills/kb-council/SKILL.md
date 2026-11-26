---
name: kb-council
description: KBOS council: convene the council on a hard decision for a scored verdict, or ask one seat
argument-hint: "<decision, options, numbers, limits> | <seat>: <question> | open"
allowed-tools: mcp__kbos__council_ask, mcp__kbos__monitor
---

KBOS council: one stage, one job. Arguments: $ARGUMENTS
`open` → the screen `council` beside Claude (rules.md, rule 9).

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first.
- Layer 4: the decision text.

## Process
- **`<seat>: <question>`** (strategy, customer, offer, attention, people, operations, money,
  devils-advocate) → `mcp__kbos__council_ask`.
- **Other text** → `mcp__kbos__council` with it as `question` (`quick: true` if the user said quick).
- **Empty** → the `open` step.

## Outputs
- A seat's card, or the run id with a note that the verdict comes when the run ends (`/kb-jobs <run-id>`).
