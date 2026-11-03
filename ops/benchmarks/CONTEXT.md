# ops/benchmarks/ — the trust benchmark side by side: KBOS vs Mem0, Letta, built-in Claude and ChatGPT memory

## Purpose
Run `quality/benchmarks/trust/` on other memory systems with the same cases, events and grading, and build the
side-by-side table (M69). Mem0 and Letta run in their own venv (`.venv-compare`), with the same local model and
embedder through Ollama. The built-in Claude / ChatGPT memories have no API and are run by hand.

## Start here
- `compare.py`: the one command (`--setup` once, then a plain run; `--readme` writes the README table, `--table-only`
  runs nothing).

## File map
| File | Owns |
|---|---|
| `compare.py` | runs KBOS (`review`) and the baseline in-process, Mem0 and Letta through `run_compare.py` in `.venv-compare`; collects why a system couldn't run; writes `results/<date>-side-by-side.md` and the README table between its markers |
| `run_compare.py` | `Mem0Adapter`, `LettaAdapter`; `preflight` (package, Ollama, model, embedder, Letta server; `NOT RUN: <why>`, exit 3); `--check`; `--wiring` (Mem0 against the installed library with a stand-in model: not a score, never saved); `--save` only for a full run |
| `manual.py` | built-in Claude / ChatGPT memory by hand: `worksheet` (the same cases as the three speakers' messages) and `grade` (the benchmark's own grader, only for cases that were done) |
| `requirements-compare.txt` | the other systems' packages, pinned where it matters; never installed into KBOS's venv |

## Inputs → outputs
Cases from `quality/benchmarks/trust/cases.yaml` → `quality/benchmarks/trust/results/<date>-<system>.json` →
`results/<date>-side-by-side.md` and the README table (`kbos.evals.trustbench.side_by_side`). Manual worksheets live
in `data/benchmarks/` (gitignored).

## May depend on / must not
- May use: `kbos.evals.trustbench` (imports only yaml and paths), the other system's own client.
- Must not import: the rest of KBOS from `run_compare.py` (it runs in `.venv-compare`, where KBOS isn't installed).

## Invariants
- Every system gets the same cases, the same model and embedder, and the same grading.
- A system that can't run gets a reason, never a number; a partial run is never saved; the table is only ever
  written from saved results.
- Mem0's telemetry is off before it is imported; the adapter refuses to run otherwise.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/test_compare_bench.py` ·
`.venv-compare/Scripts/python ops/benchmarks/run_compare.py mem0 --wiring` ·
`.venv-compare/Scripts/python ops/benchmarks/run_compare.py mem0 --check`
