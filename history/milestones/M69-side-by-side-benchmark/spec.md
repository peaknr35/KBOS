---
id: M69
title: The trust benchmark side by side — KBOS vs Mem0, Letta, built-in Claude and ChatGPT memory, in one command
status: review
updated: 2026-11-03
---
# M69 — The trust benchmark, side by side

## Goal
A buyer said the 81% was "a test you wrote and pass". Run the same 112 cases on Mem0, Letta and the built-in
Claude / ChatGPT memories with one reproducible command. Show only numbers that really ran, each with its reason
and settings.

## Deliverables
- `ops/benchmarks/compare.py`: the one command.
  - `--setup` creates `.venv-compare` (gitignored).
  - A plain run does KBOS at `review` and the baseline in-process, then Mem0 and Letta in their own venv, recording
    why any system couldn't run.
  - It writes `results/<date>-side-by-side.md`; `--readme` fills the README table between its markers;
    `--table-only` runs nothing.
- `ops/benchmarks/run_compare.py`:
  - `preflight` checks the package, Ollama, model, embedder and Letta server, and prints `NOT RUN: <why>` with exit 3;
    `--check` runs only that.
  - `--wiring` checks the Mem0 adapter against the installed library with a stand-in model; it is not a score and is
    never saved.
  - A partial run is never saved.
  - Mem0 uses its own search defaults (top 20).
  - Letta's archival hits are read from `.content`. letta-client 1.12 has no `.text`, so the old code graded each
    hit's repr.
  - The Mem0 adapter refuses to run if Mem0's telemetry is on.
- `ops/benchmarks/manual.py`: the built-in Claude / ChatGPT memory, run by hand. It writes a worksheet with the same
  cases as the three speakers' messages, then `grade --save` grades the cases that were done with the benchmark's
  own grader.
- `kbos.evals.trustbench`:
  - `SYSTEMS`, `latest_results`, `side_by_side`: one column per system with a saved result, held-out per kind, dev,
    and the planted and stale counts. Systems that didn't run are listed with their reason, and the fairness note
    about the "disputed" cases is always shown.
  - `replace_between` for the README markers.
- `quality/tests/unit/test_compare_bench.py`: adapters against fake clients, preflight reasons, not-run handling,
  the table, the README markers, the manual worksheet and grading.
- `docs/benchmark.md` "Side by side", the README section, and the `ops/benchmarks/` and `results/` CONTEXT files.

## Acceptance test
```
.venv/Scripts/python -m pytest -q quality/tests/unit/test_compare_bench.py
.venv/Scripts/python ops/benchmarks/compare.py --setup
.venv-compare/Scripts/python ops/benchmarks/run_compare.py mem0 --wiring
.venv/Scripts/python ops/benchmarks/compare.py --readme
```

## Status of the numbers (2026-11-03)
KBOS (29/36 held-out) and the baseline (14/36) are in the table, rerun today. Mem0 and Letta have **not** run:
- The build machine is a cloud container, and its network policy blocks Ollama's and Hugging Face's model downloads.
- Mem0's wiring was checked there against the real mem0ai 2.2.1 and letta-client 1.12.1, with a stand-in model.
- The built-in memories wait for someone to run the worksheet.

## Human check
On a machine with Ollama and about 8 GB free, the owner:
1. runs the acceptance commands;
2. starts Letta's server for its row;
3. does at least the ChatGPT worksheet;
4. reads the table and sets `status: done`.
