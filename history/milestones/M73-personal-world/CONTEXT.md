# M73-personal-world/ — people, meetings and what you owe (proposed), with its gate

| File | What |
|---|---|
| `spec.md` | Seven parts learned from Glitch, built KBOS's way (the database stays the truth); each part has its own gate. Part 1, guard hooks, may go first |
| `hand-test.md` | The gate for parts 2-3: two weeks of a hand-kept people log, predictions first |

## Work here (the contract)
- **Load:** this file, then `spec.md` (the part you are on) and, before building parts 2-3, `hand-test.md`.
- **Skip:** other milestones; the Glitch folder itself (studied once; ideas only, no code copied).
- **Process:**
    1. Build one part at a time, only once its gate in `spec.md` is met, and say which part in its changelog entry.
    2. Plant the bug first for every new test (`factory/playbooks/move-only-refactor.md` step 3.7 spirit).
    3. Run `pytest -q`, the strict stub evals and `python ops/scripts/check_icm.py`.
- **Outputs:** one part built, its tests, and `status:` updated in `spec.md`.
- **Human check:** The owner reads the part's gate result before it is built, and tries its human check once after.
- **System role:** a new stock (people and what is owed) that could grow without end; every write from outside the owner is a proposal, so the owner's review queue is its balancing loop.
