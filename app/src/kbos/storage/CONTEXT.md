# storage/ — the one SQLite database

## Purpose
Open `data/kbos.sqlite` (WAL, busy_timeout, foreign keys), apply migrations, give each thread its own connection.

## File map
| File | Owns |
|---|---|
| `atomic.py` | `atomic_write_text` / `atomic_write_json`: temp file + fsync + `os.replace`, for every file KBOS rewrites (settings.toml, connectors.json, golden.yaml, .env, personas) |
| `db.py` | `Database` (per-thread connections), `migrate()` (each migration under `BEGIN IMMEDIATE`, re-checked once the lock is held so parallel starts never apply one twice; a failure rolls back whole, is counted in `migration_failures` and raised as `MigrationFailed`), `pending_migrations`, `copy_before_migrate` (`kbos up` keeps `data/backups/pre-migrate-*.sqlite` first, written as `.partial` and renamed only when whole), `tx()` transactions, `new_id()`, `now()`, row helpers; encryption at rest (M62): SQLCipher when `KBOS_DB_KEY` is set, `open_file` / `backup_file` for direct access, `DBError` / `DBOperationalError` to catch either engine's errors |
| `restore_test.py` | `kbos backup restore-test`: copy the live database, open the copy alone, quick check, read every table, compare row counts, time it; `data/backups/restore-test-last.json` (doctor reads it); `copies()` tells whole copies from ones that never finished |
| `encrypt.py` | `encrypt` / `decrypt` an existing database (`kbos secure encrypt-db | decrypt-db`): export, compare every table's row count, then swap |
| `migrations/0001_initial.sql` | Every table. Ownership per table: `docs/data-model.md` |
| `migrations/0014_board.sql` | the shared board: `people`, `board_tasks`, `board_comments` |
| `migrations/0015_board_context.sql` | board cards: deliverable, rubrics, origin, memory/decision links |
| `migrations/0016_answer_cache.sql` | `answer_cache`: repeated questions answered instantly (knowledge/cache.py) |
| `migrations/0044_world.sql` | the people in your work (M73): `world_*` tables; every CHECK list comes from `world/vocab.py` |

## Invariants
- Never edit a migration that has shipped. Add `NNNN_name.sql`; `migrate()` applies it once.
- Keep transactions short (`with tx(conn):`). Use `tx(conn, immediate=True)` when claiming leases.
- Binary files never go in the DB; store a path under `data/` + content hash.

## Work here (the contract)
- **Load:** this file, then `db.py` or the one migration.
- **Skip:** everything above the database layer.
- **Process:**
    1. Never edit a shipped migration: add `migrations/NNNN_name.sql`.
    2. Back up first (`copy_before_migrate` does it on `kbos up`).
    3. Run Verify, then `kbos doctor --only schema`.
- **Outputs:** one new migration plus a test.
- **Human check:** The owner checks that `kbos backup restore-test` still passes after the migration.
- **System role:** Every stock lives here. Most tables only grow. Retention now runs once a day from sleep (`maintain_if_due`), but runs, judgments, episodes and backups still have no limit.

## Verify
`pytest quality/tests/unit/system/test_storage.py`
