---
id: M57
title: Proof — approved answers, time saved, with vs without, trust ladder
status: review
updated: 2026-11-01
---
# M57 — Proof

## Goal
What a pilot needs to show value and earn trust, measured instead of claimed:
- answers the owner signed off are given again (until their sources change);
- time saved is timed by a person;
- the same model is scored with and without KBOS on the owner's own questions;
- memory autonomy is a ladder the owner climbs from their own review record.

Concepts come from the owner's earlier troubleshooting-assistant project (generic functions only).

## Deliverables
- **Approved answers.**
  - Migration `0035_approved_answers.sql`, `knowledge/approved.py` (propose, approve, retire, match, stale).
  - Served before search in `knowledge/answer.py` (`_from_approved`, labelled "Approved by you on …", no model call).
  - `kbos answers list|add|from|approve|retire`, `/api/answers`, read-only MCP `approved_answers`.
- **Time saved.**
  - Migration `0036_timings.sql`, `proof/timing.py` (start/stop/add, recurrence, cost per assisted case from usage
    events, report, save).
  - `kbos timer start|stop|add|came-back|report [--save]`, `/api/timings`.
- **With vs without.**
  - `onboard.compare` and `compare_line` / `save_compare`.
  - `kbos acceptance --compare [--save]`: the plain model (`notes="never"`) vs KBOS (`notes="always"`), scored by code;
    numbers the right answer doesn't have are counted.
- **Trust ladder.**
  - `[memory] trust_level = gated|review|auto` and `memory/metamemory/ladder.py` (level, record, suggestion).
  - The template default is `review`; `auto_accept` still reads as auto/gated.
  - `kbos memory ladder`.
- `onboard.add_evidence`: one helper writes any measured result into the next-yes proof folder.
- Tests: `test_approved_answers.py`, `test_proof.py`. Evals: `approved-answer-served`, `approved-answer-stale`,
  `timing-report`, `memory-ladder-review`, `memory-ladder-gated`.

## Out of scope
- Dashboard screens for these (API is ready).
- Role-shaped answers, accounts.
- Approval-gated uploads.

## Acceptance test
- The full suite and `kbos eval run --provider stub` pass.
- On a clean customer install:
  - approve a chat answer (`kbos answers from <id>`) and ask again → served as approved;
  - change the cited document → answered fresh, and `kbos answers list` says re-check;
  - `kbos timer add … --baseline --minutes 12`, then a timed assisted case → `kbos timer report` shows minutes saved;
  - `kbos acceptance --compare` prints both scores.

## Human check
On the first pilot: time 5 questions the usual way and 5 with KBOS, run `kbos acceptance --compare --save`, then
read what `kbos pitch` now says.
