---
id: M42
title: Spec pipeline and task graph — idea → constitution → spec → plan → tasks, cards that wait for each other
status: review
updated: 2026-10-30
---
# M42 — Spec pipeline and task graph

## Goal
Big work goes faster when it's split into small, ordered, testable tasks before anyone starts (GitHub Spec Kit,
Taskmaster, Superpowers). KBOS gets that pipeline, with a human check between stages, and a board that knows which
card waits for which.

## What changed
- **`runtime/spec.py`, `kbos spec`:** four stages, each a plain file in `data/specs/<id>/` you can edit before the next
  stage reads it: `01-constitution.md` (from `factory/templates/spec/constitution.md` + your lessons), `02-spec.md`,
  `03-plan.md`, `04-tasks.json` (key, title, brief, done when, depends_on, complexity 1-10).
  - Tasks above 7 must be split first (`kbos spec split <id> <key>`); no model answer → the plan's numbered steps.
  - `kbos spec board <id> [--agent coder]` makes the cards; each carries the whole spec's done-state for the verifier.
- **Migration 0026, board:** `depends_on`, `complexity`, `spec_id`. A move to Next/Doing waits while a dependency is
  open (with a comment saying why); when the last one is Done the card moves to Next by itself (and starts, if
  agent-ready). `kbos board next` and MCP `board_next` give the first unblocked card.
- **Surfaces:** MCP `spec_start`; board cards show complexity and "waits on N".

## Done when
- [x] All stages end in an acyclic, scored task list; edited files drive the next stage.
- [x] Cards wait for their dependencies and move on their own; `next` skips blocked cards.
- [x] Tests `test_spec.py`; eval `spec-task-graph`.
