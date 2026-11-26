# Stage 10 — Mine real complaints

One job: find what users dislike about the original, from cited sources, and turn it into a positioning angle.

## Inputs
| Layer | Path | Sections | Why |
|---|---|---|---|
| 4 | `../../run.json` | original_name, target | product name and source repo |
| 3 | `../../_config/sources.md` | all | which API tokens are available |
| 3 | `references/review-sources.md` | all | source weights and ranking |

## Process
1. Script: `reviews_mine.py` (GitHub issues, Hacker News, Reddit, Product Hunt, YouTube). Sources without tokens or network are skipped and noted.
2. Every quote keeps its URL; contact details are scrubbed.

## Outputs
| Path | What |
|---|---|
| `output/positioning.md` | what to keep, what to fix, your wedge |
| `output/complaints-ranked.csv` | clustered complaints |
| `output/praise-ranked.csv` | what not to break |
| `output/reviews-raw.json` | every quote with source |

## Human check
- None.
