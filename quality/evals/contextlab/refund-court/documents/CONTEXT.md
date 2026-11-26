# quality/evals/contextlab/refund-court/documents/ — the corpus

## Purpose
`return-policy.md` (RP-1 to RP-6), `recalls.md` and `orders/`. Part of a Context Lab suite's corpus; this CONTEXT.md is not.

## Work here (the contract)
- **Load:** this file, then the one case or result file you need (find cases by name, never by reading them all). If the task is in a subfolder (`orders/`), read that folder's guide next and stop reading here.
- **Skip:** everything outside this folder; anything this guide doesn't name.
- **Process:**
    1. Copy the nearest case as a starting point; one behaviour per case.
    2. Never edit a case after a run that reported it; add a new one.
    3. Run `kbos eval run --provider stub --only <id>`, then `--strict` for all.
- **Outputs:** one case file (or one dated result file); nothing else.
- **Human check:** The owner reads the case's description: it states what must and must not happen, in their words.
