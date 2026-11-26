---
name: kb-evals
description: KBOS evals: latest eval results, or run the eval suite
argument-hint: "[run] | open"
---

KBOS evals: one stage, one job. Arguments: $ARGUMENTS
`open` → the screen `evals` beside Claude (rules.md, rule 9).

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first.
- Layer 4: the latest eval run.

## Process
- **Empty** → the `open` step (Evals shows the latest results and what changed).
- **`run`** → it costs model calls: ask first in one line. On a yes, run `kbos eval run` in the KBOS folder (the one with START.bat; its `.venv/Scripts/python -m kbos` if `kbos` isn't on PATH), in the background.

## Outputs
- Pass rate and the failing cases when it ends.
