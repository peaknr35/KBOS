# Stage 09 — Score parity

One job: measure how much of the spec the rebuild delivers and what to build next.

## Inputs
| Layer | Path | Sections | Why |
|---|---|---|---|
| 4 | `../04_understand/output/SPEC.md` | all | features and weights |
| 4 | `../08_verify/output/verify-report.json` | all | what works |
| 3 | `references/parity-rubric.md` | all | weights and formulas |

## Process
1. Script: `parity_score.py` (must 5 / should 3 / could 1, trajectory, gain per hour).

## Outputs
| Path | What |
|---|---|
| `output/parity-report.md` | score and top next features |
| `output/parity-matrix.csv` | every feature and status |
| `output/trajectory.csv` | projection |
| `output/next-best.md` | ranked backlog |

## Human check
- None (report only).
