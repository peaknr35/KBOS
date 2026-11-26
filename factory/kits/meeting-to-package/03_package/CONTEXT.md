# Draft the useful package

Inputs, relative to this folder:
- ../02_review/output/marks.md, after the person reviews it
- ../01_input/brief.md
- ../01_input/notes.md, to verify only the selected claims
- ../_shared/rules.md

Job: draft the artifact selected in the reviewed marks. Include a short takeaway, the useful working artifact and any audience-relevant actions/open questions. Attach note IDs to commitments. Keep excluded material out. A source reference is not permission to include an internal item.

Write output/package.md. Create output/ if needed. If the marks have not been reviewed, ask for the person's review before proceeding. Do not read ../examples/ before drafting.

Human check: confirm every action, condition and sharing choice against the notes; try the checklist on one real task. Return the package as a draft. Do not publish it.

## Work here (the contract)
- **Load:** this file, then the kit's own `SKILL.md` or `START-HERE.md`, which says when each file here is read.
- **Skip:** `../01_input/`, `../02_review/`, `../_shared/`, `../_templates/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Change the kit here (the source), keeping stand-in names only.
    2. Rebuild the plugin: `kbos connect claude-code --plugin`.
    3. Run the kit's own example once.
- **Outputs:** one changed kit file; run outputs never go here (copy the kit out first).
- **Human check:** The owner runs the kit's example and stops at each review point it names.
