# migrations/ — schema history

`NNNN_name.sql`, applied once each, in order, by `storage.db.migrate()` (recorded in `schema_migrations`).
**Never edit a migration that has shipped** — add the next number. A migration that builds an index over `chunks`
(e.g. 0010) scans the whole table once: on a big library apply it while nothing else writes (see `docs/operations/troubleshooting.md`). Table ownership: `docs/data-model.md`.

Latest: `0022_unknowns.sql` (M35, research that ends in a decision).
Then `0023_work_records.sql`, `0024_learning_loop.sql`, and `0025_brain_scopes.sql` (M40: `events.scope` + its index, `insights.scope`; the index reads the events table once), `0027_engineering.sql` (M50 `eval_results.tokens_out`; M52 `judgments`), `0028_tool_sessions.sql` (M51 code-mode script sessions), `0029_nudges.sql` (M47 `nudges`, `nudge_prefs`, `memories.due_on`), `0030_voice.sql` (M48 `task_ledger`, `voice_turns`), `0031_failures.sql` (M54 the mistake log: `failures`, `failure_rules`), and `0026_task_graph.sql` (M42: `board_tasks.depends_on`, `complexity`, `spec_id`; M44: the `debt` table).

## Work here (the contract)
- **Load:** this file, then only the file(s) the change needs (the table above says which).
- **Skip:** everything outside this folder; anything this guide doesn't name.
- **Process:**
    1. Reproduce the behaviour in a test first, and see it fail.
    2. Change the one file; keep this folder's rules (above) true.
    3. Run Verify: `.venv/Scripts/python -m pytest -q` on the nearest test file; update this guide if a file's job changed.
- **Outputs:** the changed code plus its test.
- **Human check:** The owner runs the verify command and tries the one behaviour that changed; it must do what the change said, and nothing else may differ.
