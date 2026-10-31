# quality/evals/contextlab/launch-control/ — Launch Control (competition demo)

## Purpose
A Context Lab suite. `tasks.yaml` holds the questions and the answer key (never sent to a model).

## File map
| Path | Owns |
|---|---|
| `tasks.yaml` | tasks, strategies, perturbations, the answer key |
| `documents/` | the rulebook, sensors, waivers and eight telemetry snapshots |
| `contracts/` | the ICM folder: identity, decision procedure, two worked examples (the treatment) |
| `distractors/` | `old_rules.md`: archived rules, added by a perturbation |
| `README.md` | how the control and treatment differ and how to reproduce |

## Verify
`kbos contextlab run launch-control --provider stub`
