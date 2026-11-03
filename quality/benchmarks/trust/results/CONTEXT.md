# quality/benchmarks/trust/results/ — one file per benchmark run

`<date>-<system>.json`: the system, its version and settings (`meta`), every case's result and what the system
returned, and the totals. Written by `kbos trustbench --save` and `ops/benchmarks/run_compare.py --save`; never edited
by hand. Also written by `ops/benchmarks/manual.py grade --save` (built-in Claude / ChatGPT memory, run by a person:
`meta.manual = true`, and only the cases that were done). `<date>-side-by-side.md` is the comparison table
`ops/benchmarks/compare.py` builds from the newest result per system; the README table is the same text.
