# quality/evals/contextlab/refund-policy/ — Refund policy (the demo)

## Purpose
A Context Lab suite. `tasks.yaml` holds the questions and the answer key (never sent to a model).

## File map
| Path | Owns |
|---|---|
| `tasks.yaml` | tasks, strategies, perturbations, the answer key |
| `documents/` | the corpus: the policy, its exceptions, shipping |
| `distractors/` | an archived policy and a marketing draft, added by perturbations |

## Verify
`kbos contextlab run refund-policy --provider stub`
