# Map the current work

Inputs, relative to this folder:
- ../01_input/brief.md
- ../01_input/call-notes.md
- ../_shared/discovery-method.md

Job: map the current process under Process, Artifacts, Exceptions, Ownership and Data. Cite note IDs for each fact. State which artifacts have merely been mentioned. Add a Questions section for gaps, including frequency, cost, examples and approvals where missing.

Write output/process-map.md; create output/ if needed. Do not read ../examples/ before drafting. Do not invent a new process and label it current.

Human check: verify the map against the notes, correct owners and steps, and choose the candidate problem to address. Stop for the person's review before scope drafting.

## Work here (the contract)
- **Load:** this file, then the kit's own `SKILL.md` or `START-HERE.md`, which says when each file here is read.
- **Skip:** `../01_input/`, `../03_scope/`, `../_shared/`, `../_templates/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Change the kit here (the source), keeping stand-in names only.
    2. Rebuild the plugin: `kbos connect claude-code --plugin`.
    3. Run the kit's own example once.
- **Outputs:** one changed kit file; run outputs never go here (copy the kit out first).
- **Human check:** The owner runs the kit's example and stops at each review point it names.
