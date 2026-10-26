# Runtime

## Stage vs status (two different things)
- **Stage** (where in the workflow): `planning · researching · writing · verifying · final_report`
- **Status** (execution state): `queued · running · blocked · awaiting_input · done · failed · canceled`

## The turn loop (`app/src/kbos/runtime/turn_loop.py`)
Each worker task runs this loop; every numbered step emits an event the dashboard shows.
1. Load checkpoint (`checkpoints` table) — resume mid-task after a crash.
2. Compile context (`context/compiler.py`) — persona instructions + stage CONTEXT.md + input artifacts +
   recalled memory ids + allowed tools + token budget → a manifest, hashed and stored as an artifact.
3. Ask the model for the next action as JSON: `{"tool": name, "args": {...}}`, `{"ask": question}` or `{"final": ...}`.
4. Validate: tool in persona's allowed list, permitted by privacy mode, budget left.
5. Approval if the tool is marked `requires_approval` in `factory/config/policies/permissions.yaml` → status `awaiting_input`.
6. Execute the tool.
7. Persist observation + event.
8. Commit checkpoint.
9. Continue, block (`ask`), finish (`final`, validated against the stage schema), or fail after `max_steps`.

## Durability
- Tasks are claimed with `BEGIN IMMEDIATE` + lease (`lease_owner`, `lease_expires_at`); a heartbeat extends it.
- Expired leases are reclaimed by any worker (attempt + 1, max 3).
- A task becomes runnable only when every `depends_on` task is `done` (outputs committed first).
- External writes use `idempotency` keys (calendar events, WhatsApp sends, Docs export).
- Browser disconnects never cancel. `POST /api/runs/{id}/cancel` is the only cancel.
- SSE events have integer ids; clients reconnect with `Last-Event-ID` and get the missed events replayed.

## Limits (config `[runtime]`)
`max_parallel_tasks = 2`, `max_repairs = 1`, `max_steps = 8`, `lease_seconds = 60`, per-run `budget_tokens`.
