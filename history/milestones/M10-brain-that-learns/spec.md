---
id: M10
title: Brain that learns (from an earlier prototype)
status: review
updated: 2026-10-25
---
# M10 — Brain that learns

## Goal
Sleep consolidation builds synapses, tags and insights (themes, duplicates, stale threads, conflicts, optional cited
synthesis) and rebuilds claims while you're idle; recall uses synapses (associative + Hebbian); neuromodulators
(DA/ACh/NE/5HT) report the system's state honestly.

## Deliverables
- `src/kbos/neuro/` (`sleep.py`, `modulators.py`, `CONTEXT.md`), `[sleep]` settings
- `memory/recall.py` associative recall + `strengthen`; `Memory.mark_recalled` wires co-recalled memories
- `/api/brain` adds synapses, insights, claims, release, modulators, last_sleep; `POST /api/brain/sleep`; `kbos sleep`
- server lifespan runs `sleep_loop` (idle ≥ 10 min, ≤ hourly, only when memories changed, never during another job)

## Acceptance test
`pytest tests/unit/memory/test_neuro.py`

## Human check
UI (modulator meters, insights, Sleep now) lands in M13.
