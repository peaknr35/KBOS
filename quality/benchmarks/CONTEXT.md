# quality/benchmarks/ — public numbers, the same test for every system

## Purpose
Benchmarks that compare KBOS with other systems on one shared test set, with the method published next to the
numbers. Unlike `evals/` (KBOS-only regression checks), a case here must make sense for any system.

## Start here
- `trust/` — can you trust what a memory system knows about you? (M61)

## Invariants
- Cases are written before any system is run on them; held-out cases are never used for tuning.
- A number goes into the README only after the owner has seen it, with a link to the method.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/test_trustbench.py`
