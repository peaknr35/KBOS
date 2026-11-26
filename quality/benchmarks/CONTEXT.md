# quality/benchmarks/ — public numbers, the same test for every system

## Purpose
Benchmarks that compare KBOS with other systems on one shared test set, with the method published next to the
numbers. Unlike `evals/` (KBOS-only regression checks), a case here must make sense for any system.

## Start here
- `trust/` — can you trust what a memory system knows about you? (M61)
- `portability/` — does a capsule carry a project to the next model better than a pasted summary? (M68; `cases.yaml`,
  run by `ops/benchmarks/run_portability.py`, results in `portability/results/`)

## Invariants
- Cases are written before any system is run on them; held-out cases are never used for tuning.
- A number goes into the README only after the owner has seen it, with a link to the method.

## Work here (the contract)
- **Load:** this file, then the one case or result file you need (find cases by name, never by reading them all). If the task is in a subfolder (`portability/`, `trust/`), read that folder's guide next and stop reading here.
- **Skip:** `../evals/`, `../tests/`; anything this guide doesn't name.
- **Process:**
    1. Copy the nearest case as a starting point; one behaviour per case.
    2. Never edit a case after a run that reported it; add a new one.
    3. Run `kbos eval run --provider stub --only <id>`, then `--strict` for all.
- **Outputs:** one case file (or one dated result file); nothing else.
- **Human check:** The owner reads the case's description: it states what must and must not happen, in their words.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/runtime/test_trustbench.py quality/tests/unit/memory/test_portability.py`
