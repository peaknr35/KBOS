# Parity Rubric (Stage 09)

How features get weighted, scored, and projected.

## Weights
- **Must-have** (weight 5): the core value prop. Without it, the product
  does not exist. Examples: a note app with no note editor.
- **Should-have** (weight 3): expected baseline. Users notice its absence
  within an hour. Examples: search, sync, dark mode.
- **Could-have** (weight 1): nice to have. Users notice its absence over
  weeks. Examples: themes, keyboard shortcut customization.

## Status values
- `shipped` — in rebuild, passes verify
- `partial` — in rebuild, fails some verify cases
- `planned` — in backlog, not built
- `skipped` — intentionally excluded (note why in parity-matrix.csv)

## Score formula
```
weighted_total     = sum(weight_i for each feature)
weighted_shipped   = sum(weight_i if shipped)
weighted_partial   = sum(weight_i * 0.5 if partial)

parity_score = (weighted_shipped + weighted_partial) / weighted_total
```

Report as percentage. 1.00 = full parity on in-scope features (skipped
features are excluded from the denominator).

## Trajectory projection
Historical build velocity measured in weight-points-shipped per week
(rolling 4-week average). Projection:
- t+1 week: current + 1 * velocity
- t+1 month: current + 4 * velocity
- t+3 months: current + 12 * velocity

Cap at weighted_total. If no history, use 0.5 * (M-size features per week)
estimate.

## "Next-best" ranking
For each planned feature:
```
gain_per_hour = feature_weight / effort_hours
```
Where `effort_hours`:
- S = 2
- M = 8
- L = 24
- XL = 80 (flag for break-down)

Sort descending. Top of list = next sprint.

## Must-have examples by product category

| Category | Must-haves |
|---|---|
| Note app | Create, edit, delete, search, sync |
| Dashboard | Load data, render chart, filter, refresh |
| Auth service | Sign up, sign in, sign out, session persist |
| CLI tool | Primary command works with documented flags |
| API client | Every documented endpoint callable |

If `SPEC.md` has a public interface you haven't mapped to must/should/could,
the matrix is incomplete. Send user back to 04 to tag it.
