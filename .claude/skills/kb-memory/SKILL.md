---
name: kb-memory
description: "KBOS memory: recall what KBOS knows, save a memory, or see memories waiting for review"
argument-hint: "[query] | remember: <text> | review | open"
allowed-tools: mcp__kbos__recall, mcp__kbos__remember, mcp__kbos__memory_review
---

KBOS memory: one stage, one job. Arguments: $ARGUMENTS
`open` → the screen `memory` beside Claude (rules.md, rule 9).

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first.
- Layer 4: `$ARGUMENTS`; matching memories.

## Process
- **`remember: <text>`** → `mcp__kbos__remember` (kind: preference, fact, decision, commitment or note).
- **`review`** or **empty** → `mcp__kbos__memory_review`: what waits and why (rule 6: never approve).
- **Anything else** → `mcp__kbos__recall` with it as the query. DISPUTED lines: ask the user which is right.

## Outputs
- Memories with kind and id; a saved memory's id.

## Verify
After `remember`, `recall` it once and confirm it is there (or say it went to review).
