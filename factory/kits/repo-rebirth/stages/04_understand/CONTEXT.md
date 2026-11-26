# Stage 04 — Write the behaviour spec

One job: describe what the code does and why, never how it is written. The spec is the only thing stage 07 may read.

## Inputs
| Layer | Path | Sections | Why |
|---|---|---|---|
| 4 | `../../quarantine/` | all | the code (read-only) |
| 4 | `../02_scan/output/scan-report.md` | findings | flagged files to skip |
| 4 | `../03_recon/output/facts.json` | all | everything the spec must cover |
| 4 | `../03_recon/output/recon-map.md` | all | structure to follow |
| 3 | `references/spec-templates.md` | all | the four document skeletons |

## Process
1. Agent writes the four documents from the templates.
2. Tag every `## Interface` in SPEC.md with [must]/[should]/[could] and [S]/[M]/[L]/[XL].
3. Script: `spec_lint.py --freeze` rejects code and copied source prose, then records the spec hash in the ledger.

## Outputs
| Path | What |
|---|---|
| `output/ARCHITECTURE.md` | summary, entry points, modules, data flow |
| `output/SPEC.md` | behaviour contracts |
| `output/DEPENDENCIES.md` | keep / swap / drop |
| `output/PROMPTS.md` | one build prompt per module |
| `output/spec-lint.md` | lint verdict |
| `output/spec-coverage.md` (optional) | coverage of the code facts |

## Verify
- Spec covers at least 70% of `../03_recon/output/facts.json` (prompt_score.py).
- Spec lint passes; after sealing, the spec hash must not change.

## Human check
- Guarded/manual: read the spec and `rrs.py approve 04_understand --note`. A misread here propagates everywhere.
