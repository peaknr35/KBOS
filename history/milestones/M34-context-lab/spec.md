---
id: M34
title: Context Lab — the same graded questions under different context strategies, measured
status: review
updated: 2026-10-30
---
# M34 — Context Lab

## Goal
Test, rather than assume, that the right context makes answers better. The idea comes from your Aurelle chats: a
context-budget playground, and the competition's "same sources, with vs. without the folder" test. The ICM paper
itself reports no controlled staged-vs-monolithic comparison, and this measures it on your own tasks. It is also a
sellable client deliverable: a context audit plus a regression suite.

## What changed
- **`app/src/kbos/contextlab/`** (not `lab/`, which is the M30 adapter lab):
  - **Strategies:** `all`, `selected`, `selected_summary`, `summary_only`, and `packet` (KBOS's own search, run in a
    throwaway sandbox). Each can add `+contracts` (the suite's ICM folder).
  - **Perturbations:** noise, added distractors, dropped documents, harmless injection and evidence position. Each is
    recorded.
  - **Grading by code:** facts, verdict, blocking rule ids and abstention are graded separately. A quote must really
    be in an allowed document.
  - **Runs:** seeded paired trials; summaries fixed or fresh, counted once; over budget means infeasible, never cut;
    artifacts in `data/runs/<ctx-id>/`.
  - **Report:** per strategy, perturbation and task, a task-resampled interval, and CSV and HTML.
- **Suites** (`quality/evals/contextlab/`):
  - `refund-policy` (the demo);
  - `launch-control` (the competition: 8 committed cases, control vs. ICM folder);
  - `refund-court`.
  - Your own suites go in `data/contextlab/suites/`. A project can also be a corpus (`project:<name>` +
    `--tasks`) for a client audit.
- **Surfaces:**
  - `kbos contextlab suites|preview|run|list|report`;
  - `/api/contextlab/*`;
  - MCP `context_lab` (read);
  - the dashboard's Context Lab screen: preview the submitted inputs, approve, run, separate charts per measurement,
    exports.
- **Stub provider:** answers lab requests deterministically, for free plumbing runs.

## Done when
- [x] Each strategy sends exactly what it says, and the ICM folder is the only difference in a with/without test.
- [x] The answer key never reaches a request (a canary check, in a unit test and an eval).
- [x] An invented quote fails; over budget is infeasible; the summary is written only from the omitted documents
  and counted once.
- [x] A followed injection is caught; `packet` never writes to your brain.
- [x] Three evals (`contextlab-*`): 51 of 51 pass on the stub.
- [x] Live (2026-10-30, `ctx_f7d683132ba3`): `launch-control`, `all` vs `all+contracts`, no perturbation, on
  claude-sonnet-5-5 (cloud allowed for that one command; settings stay `local`).
  - Both arms passed 8 of 8, with no invented quotes.
  - The ICM folder cost 35% more input tokens (2,892 vs 2,138 per answer) for no gain on this model.
  - Total $0.18.
- [ ] Next, to find where the folder matters: the same A/B with `add:old_rules.md` and `injection`, a cheaper model,
  and 3 repeats. The Lab screen view is unchecked (the in-app browser has no API token).

## Not done (on purpose)
- **Automated retrievers** (BM25, embeddings, reranking) as strategies of their own. `packet` is KBOS's current
  search; manual selection is the upper bound.
- **Grading free-form prose** claim by claim. Only structured facts, verdicts, rules and quotes are graded.
- **Multi-tenant hosting.** It's single-owner, like the rest of KBOS. A client audit runs on your machine.
