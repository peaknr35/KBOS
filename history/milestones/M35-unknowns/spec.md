---
id: M35
title: Unknowns — research that ends in a decision, an experiment or a board task
status: review
updated: 2026-10-30
---
# M35 — Unknowns

## Goal
Your research → development chat put it plainly: every research question should end in a decision, an experiment
or a testable task, not another note. KBOS already had decision records (`flips_if`, review dates) and the board;
this milestone ties research to them.

## What changed
- **Storage:** migration 0022 adds `unknowns`: question, category (product, technical or design), the decision it
  affects, evidence needed, the cheapest test, a time limit, status, finding, outcome and next task.
- **`memory/semantic/unknowns.py`:**
  - No decision means *later*. A decision given in words opens a draft decision.
  - At most 5 are open at once.
  - `answer()` takes proceed, change or stop. It settles the draft (`Decisions.settle`, new) or records a new
    decision, so a decided record is never rewritten. The finding becomes evidence, "revisit when" goes into
    `flips_if`, and a next step becomes a board card with a done-when.
- **Today:** shows research past its time limit.
- **Surfaces:** `kbos unknown list|add|answer|park|open`, and the MCP tools `unknowns`, `unknown_add` and
  `unknown_answer`.

## Done when
- [x] No decision → later; a decision in words opens a draft; the queue is capped at 5.
- [x] Answering settles the decision with the finding as evidence and adds the next step to the board.
- [x] A decided record is never rewritten; an overdue unknown shows on Today.
- [x] Three evals (`unknown-*`); 54 of 54 pass on the stub.

## Not done (on purpose)
- **A dashboard screen for unknowns.** The CLI, MCP and Today cover it; a screen comes if the queue gets used daily.
- **A research crew that takes an unknown as its brief automatically.** Dispatch one with the unknown's question
  and evidence needed, then answer the unknown with its report.
