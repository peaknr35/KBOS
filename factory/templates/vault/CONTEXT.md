# factory/templates/vault/ — the vault's ICM layer

One job: the wording KBOS uses to write your wiki vault's router and folder contracts (`kbos wiki layout`).

| File | Becomes |
|---|---|
| `AGENTS.md` | `KB OS/AGENTS.md` (the router; `KB OS/CLAUDE.md` points to it) |
| `folder-CONTEXT.md` | `KB OS/<type folder>/CONTEXT.md`, one per page type |

Placeholders in `{braces}` are filled by `app/src/kbos/wiki/layout.py` (counts, rows, most-linked pages); keep any
other text brace-free. Edit here, then run `kbos wiki layout`; the vault copies are regenerated, never hand-edited.

## Work here (the contract)
- **Load:** this file, then the one template you will copy.
- **Skip:** `../blueprint/`, `../next-yes/`, `../spec/`, `../troubleshooting/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Copy the template to where the new thing lives; never fill a template in place.
    2. Changing a template changes every future copy: check one existing copy still makes sense.
    3. Run `python ops/scripts/check_icm.py`.
- **Outputs:** a copy somewhere else (or one improved template).
- **Human check:** The owner opens one fresh copy: every placeholder is obvious, and nothing personal is in the template.
