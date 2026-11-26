# quality/evals/contextlab/refund-policy/distractors/ — distractors

## Purpose
`archived_policy.md` (60 days, superseded) and `marketing_draft.md` (an unapproved 90-day idea), added only by a perturbation. Part of a Context Lab suite's corpus; this CONTEXT.md is not.

## Work here (the contract)
- **Load:** this file, then the one case or result file you need (find cases by name, never by reading them all).
- **Skip:** `../documents/`; anything this guide doesn't name.
- **Process:**
    1. Copy the nearest case as a starting point; one behaviour per case.
    2. Never edit a case after a run that reported it; add a new one.
    3. Run `kbos eval run --provider stub --only <id>`, then `--strict` for all.
- **Outputs:** one case file (or one dated result file); nothing else.
- **Human check:** The owner reads the case's description: it states what must and must not happen, in their words.
