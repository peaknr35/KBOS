# factory/rubrics/ — grading specs for deliverables

## Purpose
One markdown file per rubric. The file IS the grading spec: a checklist plus an output contract that a person or a
model follows exactly. Rubrics grade what KBOS hands back (reports, drafts, specs); `quality/evals/` grades KBOS itself.

## File map
| File | Grades | Verdicts |
|---|---|---|
| `task-definition.md` | a spec before dispatch (judgment part; `delegatable()` does the deterministic part) | DELEGATABLE / BOUNCE |
| `completeness.md` | a deliverable against its spec, line by line | DONE / NOT DONE |
| `principles.md` | the reasoning of a plan or recommendation (edit to how you think) | PASS / FAIL |
| `voice.md` | writing meant to go out as you (ships generic; make it yours) | PASS / FAIL |
| `reasoning-gate.md` | any report, plan or fix before it ships: eight questions, residuals binned (M67) | PASS / FAIL |
| `publish-safety.md` | anything public or sent to people; run last | CLEARED / HOLD |

## How they are used
- On demand: `kbos grade <rubric> <file | run_id>`, `kbos grade list`, or the MCP tool `grade`.
- In a run: a spec line `**Rubrics:** voice, principles` makes the verifier grade the report against them
  (`app/src/kbos/runtime/rubrics.py`). A FAIL is a `requirement` issue, so the bounded repair rewrites the report.
  `publish-safety` never auto-fixes: a HOLD stops the run and asks you (`kbos answer <run> yes|no|<what to change>`).

## Invariants
- Keep each rubric's output contract block; graders and people both rely on it.
- No names, secrets or private goals in a rubric: they are read into model prompts.
- New rubric = new `<name>.md` here; it is picked up by name, no code change.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/test_rubrics.py`
