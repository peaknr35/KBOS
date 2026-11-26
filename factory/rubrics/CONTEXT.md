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

## Work here (the contract)
- **Load:** this file, then the one file the task names.
- **Skip:** `../config/`, `../contracts/`, `../kits/`, `../playbooks/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Copy the nearest existing file as the starting point; keep its shape.
    2. No secrets here: name the env var; the value lives in `.env`.
    3. Run `kbos doctor` (and the eval or test this guide names), and read the rows for what you changed.
- **Outputs:** one config, rule or stage file.
- **Human check:** The owner reads the changed file and the doctor row: the system now behaves as the file says.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/runtime/test_rubrics.py`
