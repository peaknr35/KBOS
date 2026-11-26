# One meeting, one package

This workspace is a small pipeline. Copy it for each meeting.

| Folder | Job |
|---|---|
| 01_input | Hold the meeting brief and unchanged source notes. |
| 02_review | Decide which facts and lessons deserve a useful artifact. |
| 03_package | Draft the package from the person's reviewed marks. |
| _shared | Hold rules that apply to every run. |
| _templates | Hold blank input files for a new meeting. |
| examples | Hold authored expected outputs for the fictional exercise. |

State is visible in the outputs: no marks means review has not been drafted; marks without a package means packaging is still ahead. A file's existence means it was drafted, not approved. Ask the person before using a proposed review as approved input. A revised source or marks file requires another check.

All supplied example data is fictional. Real source material belongs in a separate copy under its owner's control.

## Work here (the contract)
- **Load:** this file, then the kit's own `SKILL.md` or `START-HERE.md`, which says when each file here is read. If the task is in a subfolder (`01_input/`, `02_review/`, `03_package/`, `_shared/`, `_templates/`…), read that folder's guide next and stop reading here.
- **Skip:** `../discovery-to-scope/`, `../icm-architect/`, `../repo-rebirth/`, `../website-icm-architect/`; anything this guide doesn't name.
- **Process:**
    1. Change the kit here (the source), keeping stand-in names only.
    2. Rebuild the plugin: `kbos connect claude-code --plugin`.
    3. Run the kit's own example once.
- **Outputs:** one changed kit file; run outputs never go here (copy the kit out first).
- **Human check:** The owner runs the kit's example and stops at each review point it names.
