---
id: M30
title: The adapter lab — the learning ladder's last rung, only with proof
status: review
updated: 2026-10-29
---
# M30 — The adapter lab

## Goal
llm-factory's last rung: train a small adapter only when memory and lessons have provably not fixed a *behaviour*,
on a local model, and ship it only if it beats the base model with no regression. Facts are never trained.

## What changed (`app/src/kbos/lab/`, `[lab]` settings, `kbos lab …`)
- **`status()`:** six checks, each with its reason:
  - behaviour failures (`reasoning` / `retrieved_not_used` ≥ `min_failures` in `window_days`);
  - lessons tried first;
  - labelled episodes ≥ `min_episodes`;
  - a held-out split;
  - the default model is local;
  - your approval of *this* dataset (by hash).
- **`dataset.build()`:**
  - 👍 answers → (question + the passages they cited) → the answer (teaches citing); 👍 abstentions teach abstaining.
  - 👎 answers are never targets, and corrections go to memory, not the model.
  - Emails, phone numbers and secrets are masked, near-duplicates dropped, and a deterministic split made.
  - Output under `data/lab/datasets/<hash>/`.
- **`train.prepare()` / `run()`:**
  - QLoRA config for 6 GB (4-bit, r 16, sequence length 1024) and an Unsloth script for *your* training environment
    (`[lab] train_python`).
  - `run` refuses unless eligible, with a time limit. KBOS installs nothing.
- **`release`:**
  - `behaves` / `heldout_score`, and `compare`: ships only if it beats the base on held-out tasks with no drop in
    abstain / citation / injection / memory evals.
  - `release` writes an Ollama Modelfile with `ADAPTER` (`kbos-tuned:vN`) and a manifest; `rollback` restores the
    previous one.
  - Using the adapter is your `[models] default`, never automatic.

## Done when
- [x] Status refuses until every check passes, and `train.run` refuses when not eligible.
- [x] The dataset masks details, never contains corrections, and drops near-duplicates.
- [x] The held-out split never trains, and the build is deterministic.
- [x] Behaviour scoring works, a regressing or non-winning adapter never ships, and release and rollback update the
  manifests.
- [ ] Live: you install a training environment (Unsloth on the RTX 2060), collect about 200 labelled answers, then
  `kbos lab dataset` → `approve` → `prepare` / `train` → `compare` → `release`.

## Remove in this milestone
- The M29 aliases at the old memory paths (`memory/<module>.py`, `neuro/sleep.py`), once nothing outside KBOS uses
  them.
