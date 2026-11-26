# history/ — how KBOS was built

## Purpose
The build record: one folder per milestone under `milestones/`, each with a `spec.md` whose `status:` frontmatter
is the project's only status board. Read it to learn why a feature exists or what "done" meant for it.

## What's here
- `milestones/` — M0–M16 specs (goal, deliverables, acceptance test). Its `CONTEXT.md` lists them in order.

## Rules
- Status = scan `milestones/*/spec.md` frontmatter. Don't keep another table.
- New milestone: copy `factory/templates/milestone-spec.md`.

Skip this folder for day-to-day coding; the code's own `CONTEXT.md` files are current.

## Work here (the contract)
- **Load:** this file, then the one milestone's `spec.md` the task names (never all of them). If the task is in a subfolder (`milestones/`), read that folder's guide next and stop reading here.
- **Skip:** `../KB OS/`, `../_archive/`, `../app/`, `../changelog/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. A new milestone: copy `factory/templates/milestone-spec.md` to `M<N>-<slug>/spec.md` and add its row here.
    2. `status:` in the spec's frontmatter is the only status record; only the owner moves `review` to `done`.
    3. Run `python ops/scripts/check_icm.py`.
- **Outputs:** one spec (and its row in this guide).
- **Human check:** The owner reads the spec's first screen: what it does for them, what is out, and how it is verified.
