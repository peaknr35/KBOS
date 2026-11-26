# Blank inputs

Copy brief.md and call-notes.md into 01_input/ in a fresh workspace. Copy practice.md into _shared/ and fill it with your actual capabilities. Use the blank prompts, not facts from the fictional client.

## Work here (the contract)
- **Load:** this file, then the kit's own `SKILL.md` or `START-HERE.md`, which says when each file here is read.
- **Skip:** `../01_input/`, `../02_map/`, `../03_scope/`, `../_shared/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Change the kit here (the source), keeping stand-in names only.
    2. Rebuild the plugin: `kbos connect claude-code --plugin`.
    3. Run the kit's own example once.
- **Outputs:** one changed kit file; run outputs never go here (copy the kit out first).
- **Human check:** The owner runs the kit's example and stops at each review point it names.
