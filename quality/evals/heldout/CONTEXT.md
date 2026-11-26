# evals/heldout/ — memory wordings the rules were not written for

## Purpose
Batches of sentences that test the memory gate (`app/src/kbos/memory/metamemory/admission.py`) on wordings nobody
looked at while writing its patterns, so the score shows how well the rules generalise, not how well they fit the
probe cases. Run by the eval cases `memory-heldout` (batch 1) and `memory-heldout-2` (batch 2).

## File map
| File | Owns |
|---|---|
| `memory-phrasings.yaml` | batch 1 (30). Scored 24/30, then used to fix the rules: no longer held out, guards regressions (floor 1.0) |
| `memory-phrasings-2.yaml` | batch 2 (25). Written after those fixes, never used for tuning: the honest number (20/25, floor 0.80) |

## Invariants
- Never reword a case to make it pass. A case may be fixed before its first run if its expectation is wrong.
- Once a batch is used to change the rules, say so in its header and write a new batch for the honest number.
- Each case runs on a fresh memory (auto-accept on, judge off); checks are on what recall returns.

## Work here (the contract)
- **Load:** this file, then the one case or result file you need (find cases by name, never by reading them all).
- **Skip:** `../cases/`, `../contextlab/`, `../fixtures/`; anything this guide doesn't name.
- **Process:**
    1. Copy the nearest case as a starting point; one behaviour per case.
    2. Never edit a case after a run that reported it; add a new one.
    3. Run `kbos eval run --provider stub --only <id>`, then `--strict` for all.
- **Outputs:** one case file (or one dated result file); nothing else.
- **Human check:** The owner reads the case's description: it states what must and must not happen, in their words.

## Verify
`kbos eval run --provider stub --only memory-heldout`
