# Choose what matters

Inputs, relative to this folder:
- ../01_input/brief.md
- ../01_input/notes.md
- ../_shared/rules.md

Job: propose a compact set of marks. Identify the meeting's useful outcome, source-backed decisions/actions, open questions, excluded material and one recommended artifact. Keep dates conditional where the source does. Label optional exercises as suggestions.

For each action, check the owner, required input, due date or condition, and where the result should be sent or stored. Put any missing destination in Questions along with missing owners or dates. Do not invent a channel or link.

Write output/marks.md. Create output/ if needed. Use headings: Outcome, Keep, Actions, Questions, Exclude, Proposed artifact, Human check. Cite note IDs for facts and commitments. Do not read ../examples/ before drafting.

Human check: the person chooses the artifact, checks the source claims and exclusions, then approves or edits the marks. Stop here. Approval is supplied by the person, not inferred from the existence of a file.

## Work here (the contract)
- **Load:** this file, then the kit's own `SKILL.md` or `START-HERE.md`, which says when each file here is read.
- **Skip:** `../01_input/`, `../03_package/`, `../_shared/`, `../_templates/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Change the kit here (the source), keeping stand-in names only.
    2. Rebuild the plugin: `kbos connect claude-code --plugin`.
    3. Run the kit's own example once.
- **Outputs:** one changed kit file; run outputs never go here (copy the kit out first).
- **Human check:** The owner runs the kit's example and stops at each review point it names.
