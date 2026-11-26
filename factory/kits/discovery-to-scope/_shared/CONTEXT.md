# Shared method and capabilities

discovery-method.md defines how to map evidence and missing answers.
practice.md describes this provider's actual abilities and limits. Replace the fictional example before using the kit for your practice.

## Work here (the contract)
- **Load:** this file, then the kit's own `SKILL.md` or `START-HERE.md`, which says when each file here is read.
- **Skip:** `../01_input/`, `../02_map/`, `../03_scope/`, `../_templates/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Change the kit here (the source), keeping stand-in names only.
    2. Rebuild the plugin: `kbos connect claude-code --plugin`.
    3. Run the kit's own example once.
- **Outputs:** one changed kit file; run outputs never go here (copy the kit out first).
- **Human check:** The owner runs the kit's example and stops at each review point it names.
