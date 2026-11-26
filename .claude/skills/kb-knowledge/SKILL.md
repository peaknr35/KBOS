---
name: kb-knowledge
description: KBOS knowledge: a grounded answer from your notes, with sources
argument-hint: "<question> | open"
allowed-tools: mcp__kbos__ask, mcp__kbos__search_knowledge, mcp__kbos__brain_state
---

KBOS knowledge: one stage, one job. Arguments: $ARGUMENTS
`open` → the screen `knowledge` beside Claude (rules.md, rule 9).

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first.
- Layer 4: the question; the passages KBOS retrieves.

## Process
- **A question** → `mcp__kbos__ask`.
- **Empty** → `mcp__kbos__brain_state` (what is stored), then the `open` step.

## Outputs
- The answer with its [S#] sources; say plainly when the notes don't cover it.

## Verify
Every claim in the answer points at a source KBOS returned; drop any that don't.
