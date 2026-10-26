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
