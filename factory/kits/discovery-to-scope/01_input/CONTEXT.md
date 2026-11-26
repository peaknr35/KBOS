# Capture the discovery inputs

Inputs: the person's client brief, call notes and provider capabilities.
Job: save brief.md and call-notes.md here, and update ../_shared/practice.md with the provider's facts. Keep the source wording where it affects a commitment and add note IDs for traceability.
Outputs: these input files.
Human check: confirm that fictional data has been replaced for a real client, that the information may be used for this task, and that missing artifacts or answers remain visibly missing.

## Work here (the contract)
- **Load:** this file, then the kit's own `SKILL.md` or `START-HERE.md`, which says when each file here is read.
- **Skip:** `../02_map/`, `../03_scope/`, `../_shared/`, `../_templates/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Change the kit here (the source), keeping stand-in names only.
    2. Rebuild the plugin: `kbos connect claude-code --plugin`.
    3. Run the kit's own example once.
- **Outputs:** one changed kit file; run outputs never go here (copy the kit out first).
- **Human check:** The owner runs the kit's example and stops at each review point it names.
