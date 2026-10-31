---
id: M32
title: Memory and evidence that fit the question — history intent, admissibility, composition, echo
status: review
updated: 2026-10-29
---
# M32 — Memory that fits the question

## Goal
Apply four recent findings to what reaches the prompt:
- **What Should an Agent Forget?** (arXiv 2609.10263): keep history, but use replaced values only when the question
  asks about the past.
- **The Right Memory in the Wrong Context** (2610.07309): check each memory's scope, lifecycle and policy before it
  reaches the prompt, and record what was excluded.
- **Recall What Is Missing** (2610.15642): pick evidence for what it adds, and know what's missing.
- **Memory Echo** (2610.17763): a summary and its source are one piece of evidence.

## What changed
- **Recall (`memory/retrieval/recall.py`):**
  - `wants_history()` checks the question's wording. Only then do the replaced versions of matched memories come
    along, marked `OLD` with the date they were replaced, and they never count as current matches.
  - `_inadmissible()` checks scope, `superseded`, `expired` and `not_yet`. `RecallPacket.excluded` lists
    `{id, reason}`.
  - Migration 0021 adds `memories.valid_from`. `Memory.set_validity` sets a window, and so do
    `kbos remember --from/--until`.
- **Lessons:** `for_task(task=…)` checks `applies_when` and `exceptions` (`skip_reason`). Chat and workers pass their
  task.
- **Evidence (`knowledge/evidence.py`):**
  - `compose()` picks the best match, then the passage covering the most uncovered question terms, then the rest.
    Near-duplicates are skipped.
  - `missing` lists uncovered terms, ignoring filler, and is rendered into the evidence.
- **Wiki echo (`Knowledge._drop_echoes`):**
  - Wiki pages record `derived_from`.
  - A page that only repeats a source already in the packet is dropped.
  - A page that adds something is kept, labelled "compiled from S#: the same source".
- **Trace and UI:**
  - The answer trace and `done` event carry `excluded` and `missing`.
  - Ask shows "Not in the passages found: …" and "Left out: …".
- **Fix found on the way:** an explicit "Remember that …" skips Jev. Jev's 0.54 had turned an instruction into a
  proposal.

## Done when
- [x] A history question gets the old value and a current one doesn't.
- [x] Expired, not-yet and other-scope memories are excluded, and the trace says why.
- [x] A lesson's exception skips it.
- [x] Repeats give way to complementary passages.
- [x] `missing` names the uncovered term.
- [x] A wiki page that only echoes its source is dropped.
- [x] Five evals plus the 43 earlier ones pass on the stub (48 of 48).
- [x] Live (2026-10-29): on the real KBOS, "which version am I running" recalls only 2026.10.29.5 (.4 excluded as
  superseded). "Which version was I running before this one?" answered 2026.10.29.4 through the real model.
- Found on the way:
  - The replaced date shows the UTC day ("2026-10-30" on the evening of the 29th).
  - On the USB drive with a cold cache, the full-text OR query takes about 130 s of a 280 s search.

## Not done (on purpose)
- **Claim independence:** a wiki page and its source don't yet count as one source for claims. Claims are built from
  memories, not packets.
- **Summary-first recall** (expand on demand) is left for when the packet budget is the bottleneck.
