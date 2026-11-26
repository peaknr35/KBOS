---
id: M18
title: Decision layer (reasoning check, decision records, premise-flip evals)
status: review
updated: 2026-10-27
---
# M18 — Decision layer

## Goal
Keep memory and judgment apart: check that a report's conclusion follows from its evidence, keep decisions with the
reasoning behind them and revisit them, and test KBOS by changing premises rather than judging its tone.

## Deliverables
- Verifier issue types `logic`, `causal`, `assumption` + `conclusion` and `flips_if` (`runtime/roles.py`, `schemas.py`,
  `factory/contracts/verification.schema.json`); a passed report gets "What this rests on" (`scheduler._rests_on`).
- `memory/decisions.py` + migration `0013_decisions.sql`; `kbos decide list|add|show|confirm|outcome`; MCP `decide`,
  `decisions`; sleep insight on the review date; briefing line; outcome → linked memory; `decision` deliverable → draft.
- Eval `variants` with `verdict`, `changes_from_base`, `same_as_base`; cases `decision-premise-flip`,
  `decision-paraphrase-stable`.
- `docs/concepts/decisions.md`.

## Acceptance test
- `quality/tests/unit/runtime/test_verifier_logic.py` and `test_decisions.py` pass.
- `kbos eval run` passes the whole suite on the stub; `--only decision` passes on a real model (Gemini: launch → wait
  when runway drops, launch kept when only the wording changes).
