# M71-change-guard/ — the change guard (proposed) and its gate

| File | What |
|---|---|
| `spec.md` | What would be built, reusing graph impact, folder contracts, decisions and harness hooks (status: proposed) |
| `hand-test.md` | The gate: six real tasks, three with a hand-made brief; the owner writes predictions first |

Build nothing here until `hand-test.md` has a decision written in it.

## Work here (the contract)
- **Load:** this file, then the one milestone's `spec.md` the task names (never all of them).
- **Skip:** `../M0-structure/`, `../M1-core/`, `../M10-brain-that-learns/`, `../M11-semantic-memory/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. A new milestone: copy `factory/templates/milestone-spec.md` to `M<N>-<slug>/spec.md` and add its row here.
    2. `status:` in the spec's frontmatter is the only status record; only the owner moves `review` to `done`.
    3. Run `python ops/scripts/check_icm.py`.
- **Outputs:** one spec (and its row in this guide).
- **Human check:** The owner reads the spec's first screen: what it does for them, what is out, and how it is verified.
