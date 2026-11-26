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

## Work here (the contract)
- **Load:** this file, then the one case or result file you need (find cases by name, never by reading them all). If the task is in a subfolder (`contracts/`, `distractors/`, `documents/`), read that folder's guide next and stop reading here.
- **Skip:** `../refund-court/`, `../refund-policy/`; anything this guide doesn't name.
- **Process:**
    1. Copy the nearest case as a starting point; one behaviour per case.
    2. Never edit a case after a run that reported it; add a new one.
    3. Run `kbos eval run --provider stub --only <id>`, then `--strict` for all.
- **Outputs:** one case file (or one dated result file); nothing else.
- **Human check:** The owner reads the case's description: it states what must and must not happen, in their words.

## Verify
`kbos contextlab run launch-control --provider stub`
