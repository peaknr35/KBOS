# M72-learn-from-loss/ — learning from a visible loss (proposed) and its audit

| File | What |
|---|---|
| `audit.md` | Five findings about how KBOS learns from feedback, observed in code, through micrograd's training loop |
| `spec.md` | Tune a handful of ranking knobs on the owner's own questions, nudge-test style (status: proposed) |

Build nothing here until the gate in `spec.md` is met: at least 20 owner questions with right answers, and a baseline loss.

## Work here (the contract)
- **Load:** this file, then the one milestone's `spec.md` the task names (never all of them).
- **Skip:** `../M0-structure/`, `../M1-core/`, `../M10-brain-that-learns/`, `../M11-semantic-memory/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. A new milestone: copy `factory/templates/milestone-spec.md` to `M<N>-<slug>/spec.md` and add its row here.
    2. `status:` in the spec's frontmatter is the only status record; only the owner moves `review` to `done`.
    3. Run `python ops/scripts/check_icm.py`.
- **Outputs:** one spec (and its row in this guide).
- **Human check:** The owner reads the spec's first screen: what it does for them, what is out, and how it is verified.
