# Draft a possible scope

Inputs, relative to this folder:
- ../02_map/output/process-map.md after the person's review
- ../01_input/brief.md
- ../01_input/call-notes.md to verify selected claims
- ../_shared/practice.md
- ../_shared/discovery-method.md

Job: propose a small engagement within the practice's abilities, grounded in the reviewed map. Use sections Problem, Proposed work, Review checks, Dependencies, Exclusions, Open questions and Commercial terms. Clearly distinguish proposed deliverables from approved work.

Write output/scope-draft.md; create output/ if needed. Leave price and timing unresolved unless explicitly established. Do not fabricate ROI, access, example counts, tool integrations or client approval. If the current map has not been reviewed, stop for the person's check. Do not read ../examples/ before drafting.

Human check: can the provider deliver it, do the deliverables address the actual process, and are the unresolved terms obvious? The person chooses whether to send a proposal. Do not send it.

## Work here (the contract)
- **Load:** this file, then the kit's own `SKILL.md` or `START-HERE.md`, which says when each file here is read.
- **Skip:** `../01_input/`, `../02_map/`, `../_shared/`, `../_templates/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Change the kit here (the source), keeping stand-in names only.
    2. Rebuild the plugin: `kbos connect claude-code --plugin`.
    3. Run the kit's own example once.
- **Outputs:** one changed kit file; run outputs never go here (copy the kit out first).
- **Human check:** The owner runs the kit's example and stops at each review point it names.
