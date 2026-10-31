---
id: M39
title: Fast where it counts, safe where agents write code — real token counts, a compiler gate, kbos bench
status: review
updated: 2026-10-30
---
# M39 — Fast and safe

## Goal
A talk on why AI companies move hot code to Rust made three points:
- keep the AI work in Python, and run per-request code compiled (tiktoken is about 20× faster than its Python twin);
- memory safety;
- a compiler that refuses broken code lets an AI agent fix its mistakes before they ship.

KBOS was measured first. Its Python steps take milliseconds, and its hot paths are already compiled (SQLite FTS5,
numpy, pydantic-core), so a rewrite wouldn't help. These three points do.

## What changed
- **`tokens.py`:**
  - `count()` returns tiktoken `o200k_base` counts when tiktoken is installed and the encoding is cached in
    `data/cache/tiktoken`, else the ÷4 estimate. It never downloads by itself.
  - `kbos tokens fetch`: privacy `local` needs `--yes`.
  - Used by the context ledger, Context Lab, the verifier's wasted-context numbers, the turn / loop / council usage
    parts and the judge's tokens saved. Evidence budgets and the stub are unchanged.
  - New extra `kbos[tokens]`; `kbos doctor` reports it.
- **`runtime/codecheck.py` + `turn_loop.py`:**
  - Files written by `write_output` / `file_write` are checked when the worker answers: Python compile + ruff
    `E9,F63,F7,F82`, `node --check`, and JSON / YAML / TOML parsing.
  - Errors go back with file and line, at most twice and never on the last step. Code that still fails is flagged
    (an event, plus `code_check` in the output).
  - Nothing that writes or builds runs unasked; a missing tool is skipped.
- **`cli/bench.py` (`kbos bench [--model] [--compare]`):** Python steps, cold and warm search, random reads on the
  database's drive and its kind, vector search, and optionally a model call. Verdicts per part; results kept in
  `data/bench/`.
- **`docs/operations/performance.md`.**

## Done when
- [x] With no cached encoding there's no download and counts are the estimate; with one cached they match tiktoken.
  (The exact test is skipped until `kbos tokens fetch`.)
- [x] Broken code goes back with its line and gets fixed, clean code passes in one round, and code that stays broken
  is flagged. Ruff catches an undefined name, and a missing `node` is skipped.
- [x] The stub team loop eval: the gate fires and flags (`codecheck-error-fed-back`).
- [x] `kbos bench` writes numbers and verdicts that name the real bottleneck; 67 of 67 evals pass on the stub.
- [x] Live (2026-10-30), on your KBOS:
  - Python ≈ 0.6 ms per request;
  - cold search up to 28 s vs 1.3 ms warm;
  - 10.1 ms per random read on the Seagate USB drive, so the verdict is to move `data/` to an SSD.
- [ ] `kbos tokens fetch` (your call: a 4 MB download under privacy `local`).

## Not done (on purpose)
- **A Rust rewrite or a PyO3 extension.** `kbos bench` shows nothing in Python worth it; it will say so if that
  changes.
- **Running `cargo check` / `tsc` automatically.** They write build output; they stay approval-gated `shell_run`s.
