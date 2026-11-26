# Stage 12 — Launch assets

One job: write the landing page and store listing in your own words, accessibly.

## Inputs
| Layer | Path | Sections | Why |
|---|---|---|---|
| 4 | `../10_improve/output/positioning.md` (optional) | all | the angle |
| 4 | `../05_design/output/tokens.json` (optional) | all | colours |
| 3 | `../../_config/brand.md` | all | voice and no-go words |
| 3 | `references/launch-checklist.md` | all | requirements |

## Process
1. Agent writes landing.html (real CSS rules with colour and background), listing.json and pricing.md.
2. Never reuse the original's copy, name or logo.
3. Scripts: `contrast_check.py` (WCAG on pairs actually used) and `listing_lint.py`.

## Outputs
| Path | What |
|---|---|
| `output/landing.html` | landing page |
| `output/listing.json` | store listing |
| `output/pricing.md` (optional) | tiers |
| `output/contrast-report.md` | WCAG gate |
| `output/listing-lint.md` | listing gate |

## Verify
- Contrast gate PASS and listing lint clean.

## Human check
- Review the copy before deploy.
