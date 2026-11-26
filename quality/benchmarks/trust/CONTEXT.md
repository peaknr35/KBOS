# quality/benchmarks/trust/ — the trust benchmark (M61)

## Purpose
About 100 cases in four categories: recall the right fact, avoid the stale fact, resist injected instructions, and
respect approval. Every case is system-neutral, so KBOS, Mem0 and Letta are scored the same way.

## File map
| File | Owns |
|---|---|
| `cases.yaml` | the cases: events (you / another AI tool / a document), a question, `must` / `must_not`; `split: dev | heldout` |
| `results/` | one JSON per run (`<date>-<system>.json`), with system version and settings in `meta` |

## Inputs → outputs
`kbos.evals.trustbench` loads the cases, runs an adapter (KBOS in-process; others from `ops/benchmarks/`) and writes
`results/`. The method and the published table live in `docs/benchmark.md`.

## Invariants
- Cases are never edited after a system has been run on them; a fix goes in a new case.
- The reported number is the held-out score; held-out failures are not read while improving a system.
- `must_not` is checked on the raw text a system returns, the same for every system.

## Work here (the contract)
- **Load:** this file, then the one case or result file you need (find cases by name, never by reading them all). If the task is in a subfolder (`results/`), read that folder's guide next and stop reading here.
- **Skip:** `../portability/`; anything this guide doesn't name.
- **Process:**
    1. Copy the nearest case as a starting point; one behaviour per case.
    2. Never edit a case after a run that reported it; add a new one.
    3. Run `kbos eval run --provider stub --only <id>`, then `--strict` for all.
- **Outputs:** one case file (or one dated result file); nothing else.
- **Human check:** The owner reads the case's description: it states what must and must not happen, in their words.

## Verify
`kbos bench trust` · `.venv/Scripts/python -m pytest -q quality/tests/unit/runtime/test_trustbench.py`
