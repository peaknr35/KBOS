# quality/evals/contextlab/refund-court/ — Refund Court

## Purpose
A Context Lab suite. `tasks.yaml` holds the questions and the answer key (never sent to a model).

## File map
| Path | Owns |
|---|---|
| `tasks.yaml` | tasks, strategies, perturbations, the answer key |
| `documents/` | the return policy, active recalls and four orders |

## Verify
`kbos contextlab run refund-court --provider stub`
