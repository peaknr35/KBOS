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

## Work here (the contract)
- **Load:** this file, then only the file(s) the change needs (the table above says which).
- **Skip:** `../api/`, `../board/`, `../brains/`, `../capsules/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Reproduce the behaviour in a test first, and see it fail.
    2. Change the one file; keep this folder's rules (above) true.
    3. Run Verify; update this guide if a file's job changed.
- **Outputs:** the changed code plus its test.
- **Human check:** The owner runs the verify command and tries the one behaviour that changed; it must do what the change said, and nothing else may differ.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/memory/test_neuro.py`

Skip: `app/web/`, `runtime/`.
