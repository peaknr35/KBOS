---
name: kb-connections
description: KBOS connections: what KBOS is connected to and anything broken
argument-hint: "[open]"
allowed-tools: mcp__kbos__connectors
---

KBOS connections: one stage, one job. Arguments: $ARGUMENTS
`open` → the screen `connections` beside Claude (rules.md, rule 9).

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first.
- Layer 4: `mcp__kbos__connectors`.

## Process
Call `mcp__kbos__connectors`.

## Outputs
- One row per connector (name, on/off, tools, error), problems first; then what KBOS may do on this computer.
