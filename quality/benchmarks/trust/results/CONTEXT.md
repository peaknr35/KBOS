# quality/benchmarks/trust/results/ — one file per benchmark run

`<date>-<system>.json`: the system, its version and settings (`meta`), every case's result and what the system
returned, and the totals. Written by `kbos trustbench --save` and `ops/benchmarks/run_compare.py --save`; never edited
by hand. The published table in `docs/benchmark.md` is built from these files.
