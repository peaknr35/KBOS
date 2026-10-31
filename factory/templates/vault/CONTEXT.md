# factory/templates/vault/ — the vault's ICM layer

One job: the wording KBOS uses to write your wiki vault's router and folder contracts (`kbos wiki layout`).

| File | Becomes |
|---|---|
| `AGENTS.md` | `KB OS/AGENTS.md` (the router; `KB OS/CLAUDE.md` points to it) |
| `folder-CONTEXT.md` | `KB OS/<type folder>/CONTEXT.md`, one per page type |

Placeholders in `{braces}` are filled by `app/src/kbos/wiki/layout.py` (counts, rows, most-linked pages); keep any
other text brace-free. Edit here, then run `kbos wiki layout`; the vault copies are regenerated, never hand-edited.
