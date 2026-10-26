# migrations/ — schema history

`NNNN_name.sql`, applied once each, in order, by `storage.db.migrate()` (recorded in `schema_migrations`).
**Never edit a migration that has shipped** — add the next number. A migration that builds an index over `chunks`
(e.g. 0010) scans the whole table once: on a big library apply it while nothing else writes (see `docs/operations/troubleshooting.md`). Table ownership: `docs/data-model.md`.
