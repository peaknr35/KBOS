# Meeting inputs

Inputs: the person's meeting notes or transcript and their brief.
Job: save the source as notes.md and the audience/outcome as brief.md in this folder. Add note IDs without changing what the source means.
Output: those two input files.
Human check: confirm the audience, sharing boundaries and which information is missing before asking for review.

Do not read expected outputs or treat the fictional example as a source for a real meeting.

## Work here (the contract)
- **Load:** this file, then the kit's own `SKILL.md` or `START-HERE.md`, which says when each file here is read.
- **Skip:** `../02_review/`, `../03_package/`, `../_shared/`, `../_templates/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Change the kit here (the source), keeping stand-in names only.
    2. Rebuild the plugin: `kbos connect claude-code --plugin`.
    3. Run the kit's own example once.
- **Outputs:** one changed kit file; run outputs never go here (copy the kit out first).
- **Human check:** The owner runs the kit's example and stops at each review point it names.
