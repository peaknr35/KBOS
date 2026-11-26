# quality/evals/contextlab/launch-control/contracts/ — the ICM folder (treatment)

## Purpose
`identity.md`, `rules.md` (the decision procedure) and `examples.md` (two worked cases that are not test cases): what the `+contracts` strategies add to the system prompt. Part of a Context Lab suite's corpus; this CONTEXT.md is not.

## Work here (the contract)
- **Load:** this file, then the one case or result file you need (find cases by name, never by reading them all).
- **Skip:** `../distractors/`, `../documents/`; anything this guide doesn't name.
- **Process:**
    1. Copy the nearest case as a starting point; one behaviour per case.
    2. Never edit a case after a run that reported it; add a new one.
    3. Run `kbos eval run --provider stub --only <id>`, then `--strict` for all.
- **Outputs:** one case file (or one dated result file); nothing else.
- **Human check:** The owner reads the case's description: it states what must and must not happen, in their words.
