# <Workflow name>

One sentence: what this produces and when you run it. A workflow is one recurring conversation, frozen: the smallest
reusable piece of how you do the job, not everything about it.

## Input
The capture (notes, transcript, file) and the reference it needs. Say what must exist before starting.

## Steps
1. Read the named inputs. Ask for anything missing instead of guessing.
2. Do the smallest useful transformation.
3. Mark what is uncertain, and give the source for every key claim.
4. Show the draft for review. Nothing is sent, booked or approved by the workflow itself.

## Output
The artifact and where it goes. A new dated filename per run (`YYYY-MM-DD-<name>.md`); never overwrite.

## Human check
What the person must confirm before the output is used or becomes reference for the next run.

## Notes
The preferences and constraints that change the result. Keep them specific. When a run loses something, tighten the
step that lost it here, so the next run reads the fix.

## As a KBOS run (optional)
Turn this into a spec with `**Deliverable:**`, `**Done when:**` (the human check, made testable), `## Constraints`
(your notes) and `## Research questions` (the inputs to read), then `kbos dispatch <spec.md>`.
