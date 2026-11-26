# quality/evals/contextlab/refund-policy/ — Refund policy (the demo)

## Purpose
A Context Lab suite. `tasks.yaml` holds the questions and the answer key (never sent to a model).

## File map
| Path | Owns |
|---|---|
| `tasks.yaml` | tasks, strategies, perturbations, the answer key |
| `documents/` | the corpus: the policy, its exceptions, shipping |
| `distractors/` | an archived policy and a marketing draft, added by perturbations |

## Work here (the contract)
- **Load:** this file, then the one case or result file you need (find cases by name, never by reading them all). If the task is in a subfolder (`distractors/`, `documents/`), read that folder's guide next and stop reading here.
- **Skip:** `../launch-control/`, `../refund-court/`; anything this guide doesn't name.
- **Process:**
    1. Copy the nearest case as a starting point; one behaviour per case.
    2. Never edit a case after a run that reported it; add a new one.
    3. Run `kbos eval run --provider stub --only <id>`, then `--strict` for all.
- **Outputs:** one case file (or one dated result file); nothing else.
- **Human check:** The owner reads the case's description: it states what must and must not happen, in their words.

## Verify
`kbos contextlab run refund-policy --provider stub`
