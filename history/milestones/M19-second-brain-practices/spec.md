---
id: M19
title: Second-brain practices (dispatch gate, rubrics, revise, recap)
status: review
updated: 2026-10-28
---
# M19 — Second-brain practices

## Goal
Adopt what the second-brain starter and the AI productivity pack teach that KBOS didn't do yet: scope a task before
workers take it, grade deliverables against plain rubric files before they reach you, revise a report by commenting
instead of re-explaining, and keep meeting recaps honest about what is still open.

## Deliverables
- Spec `**Done when:**` + `**Rubrics:**` (`runtime/schemas.py`, `factory/contracts/spec.schema.json`);
  `delegatable()` gate in `kbos dispatch` (`--force`) and MCP `dispatch` (`force`); drafted specs get defaults.
- `factory/rubrics/` (task-definition, completeness, principles, voice, publish-safety) + `runtime/rubrics.py`;
  `kbos grade <rubric> <file|run>`, MCP `grade`; verifier grades listed rubrics (FAIL → requirement → repair);
  publish-safety `hold` → `accept_report` question, never auto-fixed (`verification.schema.json`).
- `scheduler.revise_run` + feedback answers on `accept_report`; `kbos revise`; MCP `answer` on a finished run.
- `recap` deliverable (writer rules); `research_stream(spec_md=)`; eval case `recap-preserves-unknowns`.
- `docs/concepts/second-brain.md`, `factory/templates/workflow.md`.

## Acceptance test
- `quality/tests/unit/runtime/test_delegatable.py`, `test_rubrics.py`, and the new cases in
  `quality/tests/integration/test_runtime.py` pass.
- `kbos eval run` passes the whole suite on the stub; `--only recap` on a real model keeps the event provisional.

## Human check
Owner fills `factory/rubrics/voice.md` (and edits `principles.md`) with their own rules, runs `kbos grade voice` on
a real draft, then sets `status: done`.
