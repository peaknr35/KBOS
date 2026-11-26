# quality/benchmarks/trust/results/ — one file per benchmark run

`<date>-<system>.json`: the system, its version and settings (`meta`), every case's result and what the system
returned, and the totals. Written by `kbos trustbench --save` and `ops/benchmarks/run_compare.py --save`; never edited
by hand. The published table in `docs/benchmark.md` is built from these files.

## Work here (the contract)
- **Load:** this file, then the one case or result file you need (find cases by name, never by reading them all).
- **Skip:** everything outside this folder; anything this guide doesn't name.
- **Process:**
    1. Copy the nearest case as a starting point; one behaviour per case.
    2. Never edit a case after a run that reported it; add a new one.
    3. Run `kbos eval run --provider stub --only <id>`, then `--strict` for all.
- **Outputs:** one case file (or one dated result file); nothing else.
- **Human check:** The owner reads the case's description: it states what must and must not happen, in their words.
