---
id: M56
title: Temporal memory you can check
status: review
updated: 2026-11-01
---
# M56 — Temporal memory you can check

## Goal
Memory keeps one current value for facts that have one ("where I live"), keeps the old ones as dated history,
answers "what was true on <date>" and "what did KBOS believe on <date>", shows contradictions instead of hiding
them, records who decided what, and lets you, not the policy or another AI tool, decide on replacements, someone
else's words and standing instructions. Questions about a time find the document passages dated then. Fixes the
failures from the 2026-10-31 memory probe; ideas from Graphiti, Mem0 and Khoj (ideas only, no code copied).
Decision records: `docs/decisions/0007-temporal-memory.md`, `0008-no-rust-rewrite.md`.

## Deliverables
**Round 1 (temporal memory)**
- Migration `0032_temporal_facts.sql`: `memories.predicate`, `value`, `superseded_by` (back-filled).
- `memory/metamemory/admission.py`: `slot()`, `SINGLE_VALUE`, update words, `ATTRIBUTION`, `INSTRUCTION`,
  `asks_for_secret`; injection cues refused below high trust.
- `memory/semantic/store.py`: same-slot duplicates, supersede-or-conflict per slot, `_close`, approval applies a
  proposed replacement, `resolve_conflict` closes the loser, `review_queue()`.
- `memory/retrieval/recall.py`: `DISPUTED` labels, `RecallPacket.disputed`, `recall_as_of()`.
- Surfaces: `kbos recall --as-of`, `kbos memory review|approve|reject|resolve`, `GET /api/memory/review`, MCP
  `recall(as_of)`, read-only MCP `memory_review`.

**Round 2 (hardening + concepts)**
- Trust-aware writes: only high-trust sources supersede; MCP → propose, workers → conflict; standing instructions from
  non-high sources wait; saying yourself what waits approves it.
- Near-match safety net for wordings no slot reads (`MAYBE_RIVAL`); different numbers are never duplicates.
- Migration `0033_memory_time_history.sql`: `expired_at` (system time) and the append-only `memory_events` table;
  `kbos memory why <id>`; purge removes events.
- Dates from the sentence (`since_date`), plans are not facts (`FUTURE`), the out-of-order rule, `--as-known`.
- Non-English without a model is proposed, not dropped; `[memory] observe` capture switch.
- Recall relevance: the newest-preferences floor only fills in when nothing matched.
- Migration `0034_chunk_dates.sql` + `knowledge/dates.py`: dates in documents, time questions boosted and labelled,
  `kbos index-dates`; an empty library says so.
- Evals: held-out wordings (`quality/evals/heldout/`, `memory-heldout*`), `retrieval-recall` over made-up fixtures,
  the `at_least` grader. Tests: `test_memory_temporal.py`, `test_memory_time_history.py`, `test_knowledge_dates.py`.
- Docs: `docs/concepts/memory.md` (Time, History, held-out scores, where the ideas come from),
  `docs/concepts/knowledge.md`, both CONTEXT.md files, CHANGELOG, README.

## Out of scope
- An entity/relationship graph (people, products) and graph traversal.
- Rewriting the past without losing what was known when, beyond the two clocks.
- Non-English slot rules; LLM sub-queries for search; a cross-encoder reranker.
- A public benchmark run (LongMemEval oracle set): next milestone.

## Acceptance test
- The full test suite and `kbos eval run --provider stub` pass (99 cases at the time of writing).
- Held-out batch 2 stays at or above 0.80; `retrieval-recall` at 1.0.
- On a clean customer install with `[memory] auto_accept = true`: "I live in Lisbon", "I live in Berlin",
  "I live in Madrid now" → `kbos recall where do I live` shows only Madrid, `--as-of 2020-01-01` shows nothing,
  `kbos memory why <id>` tells the story. With the template default (review on), the same sentences wait in
  `kbos memory review`.

## Human check
Run `kbos memory review` on your own install after a week of use: is what waits there worth your time, and is
anything kept that should have waited?
