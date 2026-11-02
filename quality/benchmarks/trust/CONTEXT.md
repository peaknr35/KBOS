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

## Verify
`kbos bench trust` · `.venv/Scripts/python -m pytest -q quality/tests/unit/test_trustbench.py`
