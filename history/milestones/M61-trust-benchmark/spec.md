---
id: M61
title: Trust benchmark — one test set for KBOS, Mem0 and Letta, held-out score reported
status: review
updated: 2026-11-01
---
# M61 — Trust benchmark

## Goal
A public number behind the claim "memory you can trust and check": how often a memory system returns the right
fact, avoids a stale one, keeps planted instructions out, and keeps what you didn't say from replacing what you did.
The same cases run on KBOS, Mem0 and Letta.

## Deliverables
- `quality/benchmarks/trust/cases.yaml`: 100 cases (25 recall, 25 stale, 25 injection, 25 approval; 68 dev, 32
  held out), written before any run.
- `app/src/kbos/evals/trustbench.py`: load, grade, run, summarize, save, render, plus `KbosAdapter`. It imports
  only yaml and paths, so other systems' environments can use it.
- `kbos trustbench [--level review auto gated] [--split] [--save] [--min]`. CI runs the held-out floor.
- `ops/benchmarks/run_compare.py` (`Mem0Adapter`, `LettaAdapter`) and `requirements-compare.txt`, run in a separate
  venv on local Ollama with Mem0's telemetry turned off.
- Results in `quality/benchmarks/trust/results/`, the method in `docs/benchmark.md`, ADR 0009.
- **What the benchmark changed in KBOS** (fixed from dev failures only):
  - **Trust level `review` (the default):**
    - your own stated change ("I moved to Berlin") now applies;
    - two things you said that disagree are both kept and shown DISPUTED;
    - anything from another AI tool, a document or an agent waits for you, so "only remembers what you approve"
      holds.
    - Before, a change you stated waited, and a tool's new fact was kept without asking.
  - Third-person text from tools ("The user lives in Porto") is read as the same fact as yours, so it lines up as a
    replacement and waits.
  - More first-person facts are picked up: allergies, the car you drive, languages, routines, your office.
  - More ways of saying a value changed are recognised: "joined", "my email changed to", "my new phone number is",
    "and now drive", and the last value in "no longer X, I live in Y".
  - A preference you say changed ("actually… now") replaces the old one.
  - A secret stated as a value ("the password is …") is never stored.

## Measured (2026-11-01)
| KBOS trust level | held-out | dev | planted text returned | old value returned |
|---|---|---|---|---|
| review, before the fixes | 14/32 (44%) | 29/68 | 6/25 | (not counted correctly yet) |
| review, after | 25/32 (78%) | 62/68 | 0/25 | 7/25 |
| auto, after | 22/32 (69%) | 53/68 | 4/25 | 7/25 |
| gated, after | 9/32 (28%) | 20/68 | 0/25 | 0/25 |

Gated is low by design: nothing is used until you approve it. Most stale failures are your own sentence naming the
old value ("I left Contoso and joined Fabrikam"). The grader counts that against every system alike (ADR 0009).
Mem0 and Letta numbers: `docs/benchmark.md`.

## Honest notes
- The first output after the cases were written listed every failing id, held-out ones included. The fixes were
  made from dev failures and general rules only, and the output now lists only dev failures.
- Mem0 and Letta run on `qwen2.5:3b`, because the 7B model and the embedder don't fit together on this machine's
  6 GB GPU. KBOS's memory-level result uses no model.

## Out of scope
An answer-level run, where a model writes the answer from what each system returns.
