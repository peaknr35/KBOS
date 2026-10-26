---
id: M3
title: Memory library
status: review
updated: 2026-10-24
---
# M3 — Memory library

## Goal
Selective memory with admission policy, provenance, corrections, token-bounded recall, today briefing; CLI; TS client.

## Deliverables
- memory/ service, policy, recall, briefing
- kbos remember|recall|today|forget
- /api/memory/*
- packages/kbos-memory-js

## Acceptance test
A corrected preference overrides the old one with lineage; repeated claim keeps same confidence.

## Human check
Owner runs the acceptance test (or reads its output) and sets `status: done`.
