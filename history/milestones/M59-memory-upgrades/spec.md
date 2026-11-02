---
id: M59
title: Memory upgrades — rolling conversation summary, recall decay
status: review
updated: 2026-11-01
---
# M59 — Memory upgrades

## Goal
- A long chat keeps its thread: the turns before the last 6 messages are folded into a short summary instead of
  being dropped.
- Recall can weigh how fresh a memory is (by kind) and how it has helped before.

Concepts come from the owner's earlier assistant project (rolling summary, recency half-life ranking), as generic
functions.

## Deliverables
- Migration `0037_conversation_summaries.sql`; `knowledge/summary.py` (`refresh`, `with_summary`, `pending`).
  `answer._history` puts the summary in front of the last 6 messages (turns still alternate). `_summarize_later`
  refreshes in the background after an answer (never delays it). No model → no summary.
- `memory/retrieval/recall.py`: `decayed_score` (relevance × freshness by kind half-life × helped/hurt) behind
  `[memory] recency_decay` (default false).
- Tests `test_m59_summary_decay.py`.

## Measured
Memory evals with decay on vs off: 30/30 both. They don't vary memory age, so there is no measured gain yet, and
decay stays off by default. Turn it on to try it; it gets switched on by default only after an eval with aged
memories shows a gain.

## Out of scope
- Summaries shown in the dashboard.
- An eval with aged memories for decay (next).

## Acceptance test
- The full suite passes.
- In a 10-turn chat, the 10th question can rely on a fact from the 1st turn (with a model available).
