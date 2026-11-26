---
id: M75
title: ICM on ingest — every imported folder gets an ICM map; moves only on the owner's yes, folder by folder
status: built (2026-11-16)
updated: 2026-11-16
---
# M75 — ICM on ingest

## Why
Messy folders get ingested and their files end up mixed together: nothing says which file routes, which is a rule,
which is reference, which is work product and which is dead. The ICM method (icm-architect, `factory/kits/icm-architect`)
answers exactly that. The owner asked that every ingest apply it, so nothing gets mixed up.

## The decision (owner, 2026-11-16)
**Map, then propose moves.** Every ingest builds an ICM map inside KBOS. The owner's folders stay untouched, except for
a move plan the owner approves folder by folder, which KBOS then carries out with an undo list. This follows the
icm-architect skill's own rules for restructuring: inventory before touching, propose before moving, never silently
delete (dead files go to `_archive/`).

## What it does
1. **The map (every folder ingest, no model call).** Each imported file gets one ICM role: **catalog** (routes:
   README, CLAUDE.md, AGENTS.md, index), **contract** (how a step works: a CONTEXT.md, a spec, workflow, SOP,
   checklist), **factory** (stable reference: config, templates, schemas, style, brand, policies, references/),
   **product** (the work itself: notes, drafts, outputs, code, data) or **dead** (archive/backup/old folders, copies,
   `.bak`, `(1)` files, exact duplicates). Each folder gets a purpose (from its own CONTEXT.md or README when it has
   one, else inferred), its role counts, and whether it already carries an ICM contract. The project gets a router
   (`router.md`, the catalog: where everything lives) and a draft guide per folder (`folders/<path>/CONTEXT.md`), all
   under `<data>/icm/<project>/`, never in the owner's folders.
2. **Finding things by it.** Each imported document carries its ICM role and folder in its metadata. `kbos icm show`
   prints the router or one folder's guide; MCP `icm_map` gives an AI tool the same, so it walks the router instead
   of searching blind.
3. **The move plan (proposed, never applied by itself).** Conservative: dead files → `_archive/<date>/…`, exact
   duplicates → `_archive/duplicates/…`, loose factory files at the top of the folder → `references/`. Nothing inside
   a git repository is ever moved (git owns those files), and nothing whose destination already exists.
   `kbos icm moves` shows it grouped by source folder; `kbos icm apply <project> --folder <path>` (or `--all`) moves
   only that group, writes an undo list, then re-imports so KBOS follows the new paths; `kbos icm undo` reverses the
   last apply.

## Out
- A model choosing roles or moving files. (A later `--infer` could draft better folder purposes; not now.)
- Moving code inside a repository, renaming, or deleting anything.
- An MCP tool that moves files: AI tools read the map; only the owner applies moves.

## Known at build time (2026-11-16), not caused by M75
- `test_inbox.py::test_a_file_is_claimed_by_exactly_one_run` fails sometimes: the Windows double-claim race in
  `inbox/process.py` (M74 follow-up 1).
- The strict eval `memory-abstain-when-irrelevant` fails in a full run on this machine (passes alone). The code
  before M75 fails it the same way here, so it is the local setup (passed here on 2026-11-13), not M75.
- Cost: the map took 0.03 s of a 3.8 s import of 93 files (one read of the folder's documents, updates by id).

## Verification
- A messy fixture folder: every file gets the expected role; the router and folder guides exist; documents carry
  `icm_role`; a folder with its own CONTEXT.md keeps its purpose.
- The plan never includes a git-tracked file, an existing destination, or a non-dead product file.
- Apply moves only the approved folder group; undo restores every file; KBOS's documents follow the new paths.
- A crash in mapping never fails the ingest.
- `pytest -q`, strict stub evals, `check_icm.py`.
