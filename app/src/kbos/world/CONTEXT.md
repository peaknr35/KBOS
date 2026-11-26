# app/src/kbos/world/ — the people in your work: people, organisations, meetings, what's owed (M73 part 2)

## Purpose
Holds who you work with and what's owed both ways, as linked rows in this workspace's database, so "what do I owe
Sam?" is a lookup, not a search. Each company is its own workspace with its own database, so two companies' people
never share a table.

## Start here
- `store.py` — `World`: the one gate (`write`), proposals, name resolution, actions, commitments → actions

## File map
| File | Owns |
|---|---|
| `vocab.py` | the one dictionary: every allowed status, kind, direction and source, and `CHECKS` (table.column → values) |
| `store.py` | `World.write(kind, payload, source)`: the owner's word applies, anything else is a proposal; `accept` / `reject` (also from `kbos memory review`); `resolve` / `one` (raises `Ambiguous`, never picks); `actions`, `close`; `log` / `last_contact`; `sync_commitments`; merging the same person |
| `dossier.py` | `kbos who` / MCP `who`: one person and everything linked; `COVERS` / `EXCUSED` for the linkage check |
| `workspaces.py` | `kbos workspace` / `work-on`: project folders, git init if needed, a staged-secret scan as the pre-commit hook (never replaces yours; honours `core.hooksPath` inside the folder, else says it's not active) |
| `transcripts.py` | `kbos meeting import`: speaker lines by rules (no model), the meeting and the actions said in it as proposals |
| `email.py` | `kbos email`: triage synced Gmail by rules learned from your corrections, drafts as files; nothing here can send |
| `rollup.py` | `kbos owed --all`: each company workspace's open actions, read-only from its own database, side by side |

## Inputs → outputs
Owner commands (`kbos contacts`, `kbos owed`), proposals from other sources, commitment memories with a due date →
rows in the `world_*` tables (migration `0044_world.sql`) and lists for the owner.

## May depend on / must not
- May use: `storage`, `paths` (rollup only).
- Must not import: providers or anything that calls a model; the MCP server (the roll-up is owner-only).

## Invariants
- Only `source="owner"` writes directly; every other source makes a `world_proposals` row (P1, P7).
- A name that matches two people raises `Ambiguous`; nothing guesses.
- Every allowed value lives in `vocab.py`; the migration CHECKs match it (a test fails otherwise) and no code here types one by hand.
- A commitment memory has at most one action (`memory_id` is unique): no second to-do list.
- The roll-up only reads; it never writes into, or copies between, workspaces.

## Work here (the contract)
- **Load:** this file, then `store.py` (or `vocab.py` for a new value).
- **Skip:** `memory/` internals beyond the `memories` columns `sync_commitments` reads; `app/web/`.
- **Process:**
    1. Write the failing case in `quality/tests/unit/memory/test_world.py` (stand-in names only).
    2. A new allowed value: add it to `vocab.py`, then a new migration (never edit `0044_world.sql`).
    3. Run Verify.
- **Outputs:** a change here and its test; a new value also brings a migration.
- **Human check:** the owner runs `kbos owed` and `kbos contacts review`, and every line is something they recognise as true.
- **System role:** the stock of people and promises. Inflow: the owner's words and approved proposals. Outflow: actions closed (`done`, `drop`, or the commitment closing). A balancing loop that waits on the owner: nothing about a person changes without their yes.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/memory/test_world.py`

## Read next only if needed
- `history/milestones/M73-personal-world/spec.md` — part 2, and part 3 (`who`, dossiers) still to come
Skip: `data/`, `references-private/`
