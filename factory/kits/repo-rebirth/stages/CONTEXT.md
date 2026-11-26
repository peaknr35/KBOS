# factory/kits/repo-rebirth/stages/ — part of `repo-rebirth`

Supporting files for the `repo-rebirth` tool. Its `SKILL.md` says when each is read; nothing here runs on its own.

What's here:
- `01_fetch/`
- `02_scan/`
- `03_recon/`
- `04_understand/`
- `05_design/`
- `06_architect/`
- `07_rebuild/`
- `08_verify/`
- `09_parity/`
- `10_improve/`
- `11_brand/`
- `12_launch/`
- `13_deploy/`

Shipped with KBOS: see `factory/kits/CONTEXT.md`. Change the tool here, then rebuild the plugin.

## Work here (the contract)
- **Load:** this file, then the kit's own `SKILL.md` or `START-HERE.md`, which says when each file here is read. If the task is in a subfolder (`01_fetch/`, `02_scan/`, `03_recon/`, `04_understand/`, `05_design/`…), read that folder's guide next and stop reading here.
- **Skip:** `../_config/`, `../scripts/`, `../setup/`, `../shared/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Change the kit here (the source), keeping stand-in names only.
    2. Rebuild the plugin: `kbos connect claude-code --plugin`.
    3. Run the kit's own example once.
- **Outputs:** one changed kit file; run outputs never go here (copy the kit out first).
- **Human check:** The owner runs the kit's example and stops at each review point it names.
