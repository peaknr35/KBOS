---
id: M4
title: Durable research runtime
status: review
updated: 2026-10-24
---
# M4 — Durable research runtime

## Goal
Director/researcher/writer/verifier, turn loop, leases, events with replay, stateless research stream, brainstorm/dispatch/monitor.

## Deliverables
- runtime/ turn_loop, roles, scheduler, worker, events
- context/ compiler + manifest
- workflows/deep-research stage contracts
- /api/runs/*, /api/research/stream

## Acceptance test
Close browser + restart worker mid-run -> run completes; workers stay within budget.

## Human check
Owner runs the acceptance test (or reads its output) and sets `status: done`.
