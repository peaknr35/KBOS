# factory/kits/icm-architect/ — part of `icm-architect`

Supporting files for the `icm-architect` tool. Its `SKILL.md` says when each is read; nothing here runs on its own.

What's here:
- `LICENSE`
- `README.md`
- `SKILL.md`
- `assets/`
- `references/`

Shipped with KBOS: see `factory/kits/CONTEXT.md`. Change the tool here, then rebuild the plugin.

## Work here (the contract)
- **Load:** this file, then the kit's own `SKILL.md` or `START-HERE.md`, which says when each file here is read. If the task is in a subfolder (`assets/`, `references/`), read that folder's guide next and stop reading here.
- **Skip:** `../discovery-to-scope/`, `../meeting-to-package/`, `../repo-rebirth/`, `../website-icm-architect/`; anything this guide doesn't name.
- **Process:**
    1. Change the kit here (the source), keeping stand-in names only.
    2. Rebuild the plugin: `kbos connect claude-code --plugin`.
    3. Run the kit's own example once.
- **Outputs:** one changed kit file; run outputs never go here (copy the kit out first).
- **Human check:** The owner runs the kit's example and stops at each review point it names.
