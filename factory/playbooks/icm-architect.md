# Playbook — ICM architect (inspect → propose → approve → migrate)

1. Read `CLAUDE.md` and root `CONTEXT.md`. Nothing else yet.
2. Name the subsystem the request is about. Read only its `CONTEXT.md` and the contexts of what it depends on.
3. Inventory: list files, imports, tests, and persisted data formats in scope. Do not move anything.
4. Classify each file: catalog · contract · factory · product · dead.
5. Write a migration map (old path → new path → role → risk) and the compatibility/data-migration risks.
6. **Stop and get the owner's approval.**
7. Apply in small batches, each independently testable. Mechanical moves only — never change behavior in the same batch.
8. Update every affected `CONTEXT.md` (and `CLAUDE.md` routing if a top folder changed) in the same change.
9. Walk test: from `CLAUDE.md`, reach the changed subsystem in ≤3 reads; each contract names its test command.
10. Report tests actually run, remaining risks, next action.

## Never
- Recursively load the whole repo.
- Move private data (`data/`, `.env`) into tracked folders.
- Delete — move to `_archive/` and say so.
- Claim a check that was not run.
