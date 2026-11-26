# Stage 13 — Preflight

One job: block the deploy unless every gate passes; never run the deploy.

## Inputs
| Layer | Path | Sections | Why |
|---|---|---|---|
| 4 | `{project}/` | all | tests, secrets, .gitignore, env docs |
| 4 | `../../ledger.jsonl` | all | integrity, freeze, window, signature |
| 4 | `../11_brand/output/clean-room-cert.md` | all | signed certificate |
| 4 | `../11_brand/output/sweep-findings.csv` | all | leftover names |
| 4 | `../07_rebuild/output/license-compat.md` | all | license gate |
| 4 | `../08_verify/output/verify-report.json` | all | behaviour gate |
| 4 | `../12_launch/output/contrast-report.md` | all | contrast gate |
| 4 | `../12_launch/output/listing-lint.md` | all | listing gate |

## Process
1. Script: `preflight.py` runs the tests and checks 15 gates. Hard gates can't be acknowledged.
2. Writes `deploy.sh` only when everything passes.

## Outputs
| Path | What |
|---|---|
| `output/preflight.md` | gate-by-gate result |
| `output/deploy.sh` (optional) | the deploy command |

## Human check
- Ackable gates (IP tier, copy REVIEW, license review): `rrs.py approve 13_deploy --ack ip|copy|license --note`.
- You run `deploy.sh` yourself.
