# ops/benchmarks/ — run the trust benchmark on other memory systems

## Purpose
Adapters that run `quality/benchmarks/trust/` on Mem0 and Letta, in their own virtual environment, with the same
local model and embedder for every system. KBOS itself runs with `kbos trustbench`.

## File map
| File | Owns |
|---|---|
| `run_compare.py` | `Mem0Adapter`, `LettaAdapter`, and the command line (`mem0 | letta`, `--model`, `--save`) |
| `requirements-compare.txt` | the other systems' packages, pinned where it matters; never installed into KBOS's venv |

## Inputs → outputs
Cases from `quality/benchmarks/trust/cases.yaml` → `quality/benchmarks/trust/results/<date>-<system>.json`.

## May depend on / must not
- May use: `kbos.evals.trustbench` (imports only yaml and paths), the other system's own client.
- Must not import: the rest of KBOS (it isn't installed in that environment).

## Invariants
- Every system gets the same cases, the same model and embedder, and the same grading.
- How each system is driven is written in `run_compare.py`'s docstring and in `docs/benchmark.md`.

## Work here (the contract)
- **Load:** this file, then the one script or config the task names.
- **Skip:** `../deploy/`, `../scripts/`; anything this guide doesn't name.
- **Process:**
    1. Scripts are read-only checks or builds unless this guide says otherwise; say what a script writes.
    2. Never push, publish or deploy from a script without the owner asking.
    3. Run the script once on this repo and read its output.
- **Outputs:** one script or config, and its row in this guide.
- **Human check:** The owner runs the command in this guide and reads what it reports.

## Verify
`<compare-venv>/Scripts/python ops/benchmarks/run_compare.py mem0 --model qwen2.5:3b --limit 3`
