---
id: M52
title: Prompt-quality scores, a decision log, small models only with proof
status: review
updated: 2026-10-30
---
# M52 — Prompt evals and small models

## What changed
- `evals/runner.py`: prompt groups, per-group fingerprints and scores in each run's summary; the gate fails a changed
  group that scores lower; `kbos eval prompts`.
- `lab/judgments.py` + table `judgments` (migration 0027): intent and memory-gate decisions with outcomes from your
  actions. `lab/small.py`: rules vs a few-shot small local model on held-out labels; `[small_models] intent`;
  `kbos lab tasks|promote|demote`.

## Done when
- [x] Outcomes recorded from Search my notes, 👍, approve/forget; secrets never logged; promotion needs 20 held-out
  labels and a 5-point win (`test_small_models.py`, eval `intent-labelled-by-search-button`).
