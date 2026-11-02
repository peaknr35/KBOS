# Playbook — implement a feature

1. Open the milestone spec in `history/milestones/` that covers it. If none does, write one from `factory/templates/milestone-spec.md` first.
2. Read the target subsystem's `CONTEXT.md`. Follow its "May depend on / Must not" rules.
3. Contracts first: if data crosses a boundary, add/adjust the JSON schema in `factory/contracts/` or the SQL migration
   (`app/src/kbos/storage/migrations/NNNN_*.sql` — never edit an applied migration; add a new one).
4. Write the test next to its peers in `quality/tests/unit` or `quality/tests/integration`. Providers are mocked with `httpx.MockTransport`.
5. Implement. Keep modules small; one module docstring saying what it owns.
6. Add or update an eval case in `quality/evals/cases/` when the change affects answer quality, memory, or safety.
7. Run `make test` (and `npm run build` in `app/web/` for UI). Paste the actual result.
   Before handing back, run the ship gate (`factory/playbooks/ship-gate.md`): observed vs inferred, residuals binned.
8. Update the folder `CONTEXT.md` and the spec's `status:` (`draft → building → review → done`).
