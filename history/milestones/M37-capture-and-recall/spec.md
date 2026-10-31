---
id: M37
title: Capture and recall — finished work becomes searchable experience the next task sees
status: review
updated: 2026-10-30
---
# M37 — Capture and recall

## Goal
MegaMind (an earlier workspace, archived) turned each finished task into memory and fed it into the next one. KBOS
had pieces of this: a 600-character note per Done card, an episode per run, and `episodes.for_task`, which nothing
called. But no record held a task's brief, deliverable and verdicts together, deliverables never reached search,
and rubric verdicts were stored nowhere.

## What changed
- **Migration 0023:** `work_records` (one per finished run) and `rubric_verdicts` (every verification, pass or fail,
  and every `kbos grade`).
- **`memory/episodic/work.py`:**
  - `capture()` runs when a run finishes done, recording whether the verifier passed it, you accepted it, or a loop
    passed or finished. It stores the brief, done-when, deliverable, verdicts, decisions, card, team and scope.
  - The deliverable is ingested into collection `work`. Failed runs aren't captured.
  - `similar()`, `block()`, and `rubric_health()` (used by M38).
- **Recall:**
  - Workers get "Similar past work" (up to 3 records plus what went wrong last time, from `episodes.for_task`),
    recorded in the manifest as `past_work_runs`.
  - Answers can cite past work when it covers the question, labelled `PAST WORK`.
- **Surfaces:** `kbos work [words]`, MCP `past_work`, and `/api/learning/work`.

## Done when
- [x] A finished run becomes one record with its files, searchable in collection `work`; capture is idempotent.
- [x] A failed run isn't captured.
- [x] Verdicts come from rubric issues, and `kbos grade` verdicts are kept.
- [x] The next similar task's workers see the past run.
- [x] Three evals (`learning-*` capture / failed / past work).
- [ ] Live: a finished board card on your KBOS, then `kbos work "<it>"` finds it.

## Not done (on purpose)
- **Back-filling older runs.** Records start with runs that finish from now on.
- **Chat answers as work records.** Chat has episodes and feedback; work records are for runs.
