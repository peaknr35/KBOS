# neuro/ — the brain's gauges

## Purpose
Four honest gauges of how KBOS is doing (concept from an earlier personal prototype, reimplemented). Sleep (consolidation) moved to
`memory/loop/consolidate.py` in M29 (its alias here was removed in M33).

## File map
| File | Owns |
|---|---|
| `modulators.py` | DA (wins vs setbacks 2 h), ACh (focus on one run 10 min), NE (running + waiting + errors), 5HT (calm) — each with a `why` line, from real tables only |
## Invariants
- Modulators move only because a number moved — no decorative animation (same rule as app/web/src/brain).

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/test_neuro.py`

Skip: `app/web/`, `runtime/`.
