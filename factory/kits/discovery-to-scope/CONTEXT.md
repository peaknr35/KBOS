# One client discovery

Copy this small pipeline for each client.

| Folder | Job |
|---|---|
| 01_input | Hold the brief and original call notes. |
| 02_map | Map the process, artifacts, exceptions, ownership and data. |
| 03_scope | Propose work within the provider's capabilities. |
| _shared | Hold the discovery method and provider capabilities. |
| _templates | Hold blank inputs for a new client. |
| examples | Hold authored comparison outputs for the fictional case. |

A map in 02_map/output/ means mapping has been drafted. A scope in 03_scope/output/ means scoping has been drafted. Files do not signify client agreement or human approval. The person's review is required between mapping and scoping. Revisit downstream work if the source or map changes.

All supplied client and provider details are fictional. Keep real client material in its own copy and apply the relevant sharing arrangements.

## Work here (the contract)
- **Load:** this file, then the kit's own `SKILL.md` or `START-HERE.md`, which says when each file here is read. If the task is in a subfolder (`01_input/`, `02_map/`, `03_scope/`, `_shared/`, `_templates/`…), read that folder's guide next and stop reading here.
- **Skip:** `../icm-architect/`, `../meeting-to-package/`, `../repo-rebirth/`, `../website-icm-architect/`; anything this guide doesn't name.
- **Process:**
    1. Change the kit here (the source), keeping stand-in names only.
    2. Rebuild the plugin: `kbos connect claude-code --plugin`.
    3. Run the kit's own example once.
- **Outputs:** one changed kit file; run outputs never go here (copy the kit out first).
- **Human check:** The owner runs the kit's example and stops at each review point it names.
