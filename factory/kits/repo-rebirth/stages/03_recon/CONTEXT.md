# Stage 03 — Map the code

One job: extract verifiable facts (screens, routes, models, behaviours, integrations) from the code.

## Inputs
| Layer | Path | Sections | Why |
|---|---|---|---|
| 4 | `../../quarantine/` | all | the code |
| 4 | `../02_scan/output/scan-report.md` | findings | files to avoid (flagged) |

## Process
1. Scripts: `recon_map.py` (screens, flows, components) and `repo_facts.py` (code facts).
2. Describe behaviour only; never copy markup, copy text or logos.

## Outputs
| Path | What |
|---|---|
| `output/recon-map.md` | overview of screens or modules |
| `output/facts.json` | code facts used to score the spec |
| `output/flows.md` | inferred user flows |
| `output/data-model.md` | fields seen in forms |
| `output/components.csv` | reusable components |
| `output/screens/` (optional) | one note per screen |

## Human check
- None. Stage 04 reviews this material.
