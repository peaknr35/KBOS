# Stage 05 — Extract design tokens

One job: turn the original's visual system into abstract tokens, never its CSS.

## Inputs
| Layer | Path | Sections | Why |
|---|---|---|---|
| 4 | `../../quarantine/` | all | CSS and HTML |
| 4 | `../03_recon/output/recon-map.md` (optional) | all | which screens matter |
| 3 | `../../_config/brand.md` | all | your own palette and type, to reconcile against |

## Process
1. Script: `tokens_extract.py`. Skipped automatically when the source has no CSS or HTML.
2. Swap in your brand where it conflicts; never store logos or images.

## Outputs
| Path | What |
|---|---|
| `output/tokens.json` (optional) | colours, type, spacing, radii, shadows |
| `output/tokens-source.md` (optional) | where each token came from |

## Human check
- None.
