---
id: M8
title: Evals
status: review
updated: 2026-10-24
---
# M8 — Evals

## Goal
kbos eval run over evals/cases, scoring quality/tokens/latency/cost, stored results, run-to-run diff, Evals screen.

## Deliverables
- evals/ cases
- src/kbos/evals runner + graders
- /api/evals, Evals screen

## Acceptance test
kbos eval run prints a scored table and diff vs previous run.

## Human check
Owner runs the acceptance test (or reads its output) and sets `status: done`.
