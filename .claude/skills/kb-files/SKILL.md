---
name: kb-files
description: KBOS files: find imported files and notes that match
argument-hint: "<search> | open"
allowed-tools: mcp__kbos__search_knowledge
---

KBOS files: one stage, one job. Arguments: $ARGUMENTS
`open` → the screen `files` beside Claude (rules.md, rule 9).

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first.
- Layer 4: the search text.

## Process
- **Text** → `mcp__kbos__search_knowledge` (limit 10).
- **Empty** → the `open` step.

## Outputs
- Title, where it lives, the matching line.
