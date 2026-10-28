# storage/ — the one SQLite database

## Purpose
Open `data/kbos.sqlite` (WAL, busy_timeout, foreign keys), apply migrations, give each thread its own connection.

## File map
| File | Owns |
|---|---|
| `db.py` | `Database` (per-thread connections), `migrate()`, `tx()` transactions, `new_id()`, `now()`, row helpers |
| `migrations/0001_initial.sql` | Every table. Ownership per table: `docs/data-model.md` |
| `migrations/0014_board.sql` | the shared board: `people`, `board_tasks`, `board_comments` |
| `migrations/0015_board_context.sql` | board cards: deliverable, rubrics, origin, memory/decision links |

## Invariants
- Never edit a migration that has shipped. Add `NNNN_name.sql`; `migrate()` applies it once.
- Keep transactions short (`with tx(conn):`). Use `tx(conn, immediate=True)` when claiming leases.
- Binary files never go in the DB; store a path under `data/` + content hash.

## Verify
`pytest quality/tests/unit/test_storage.py`
