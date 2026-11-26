# Stage 08 — Verify behaviour

One job: show the rebuild does what the spec says.

## Inputs
| Layer | Path | Sections | Why |
|---|---|---|---|
| 4 | `{project}/` | all | the rebuild to exercise |
| 4 | `../04_understand/output/SPEC.md` | all | expected behaviour |
| 3 | `references/verify-cases.md` | all | how to build cases and run the original safely |

## Process
1. Agent writes one input per interface, the expected output from the spec, and the rebuild's actual output.
2. Name files `<feature-slug>__<case>.<ext>` so parity can credit features.
3. Script: `verify_diff.py` normalises timestamps, IDs and paths, and compares JSON semantically.

## Outputs
| Path | What |
|---|---|
| `output/expected/` | expected outputs |
| `output/actual/` | rebuild outputs |
| `output/verify-report.md` | match/mismatch table |
| `output/verify-report.json` | same, machine-readable |

## Verify
- Every case matches.

## Human check
- Running the original needs an unseal you approve; it's logged and must come after `rebuild-end`.
