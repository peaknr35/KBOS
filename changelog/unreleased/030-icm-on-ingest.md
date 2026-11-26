## Unreleased — every folder you ingest gets an ICM map

- `kbos ingest <folder>` now also sorts every file by what it's for: catalog (routes), contract (how a step
  works), factory (reference), product (the work) and dead (copies, backups, old folders). It writes a router and a
  guide per folder inside KBOS, and labels each document with its role. Your folder is not touched.
- `kbos icm show <folder>` prints the router (`--folder recipes` for one folder); AI tools get it through MCP
  `icm_map`, so they walk the map instead of searching blind.
- `kbos icm moves <folder>` proposes tidying: copies and backups to `_archive/`, loose reference files to
  `references/`. Nothing moves until you run `kbos icm apply <folder> --folder <path>`; `kbos icm undo` puts it back.
  Files inside a git repository never move.

Details: [M75](../../history/milestones/M75-icm-on-ingest/spec.md).
