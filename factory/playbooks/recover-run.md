# Playbook — recover a run

1. `kbos monitor <run-id>` (or the Workers screen) — read the last events and each task's status.
2. Classify:
   - **awaiting_input** — a question or approval is pending. Answer it: dashboard, or
     `curl -X POST /api/runs/<id>/answers -d '{"task_id": "...", "answer": "..."}'`.
   - **running but no heartbeat** — worker died. Start a worker (`kbos worker` or `docker compose up worker`);
     the expired lease is reclaimed automatically within `lease_seconds`.
   - **failed** — read `tasks.error` and the last `tool`/`model` events. Fix the cause (key, budget, bad schema output).
     Retry with `kbos retry <task-id>` (resets to `queued`, attempt + 1).
   - **BYOK run after restart** — the key was never stored; the task waits for `awaiting_input` with a key request.
3. Never edit `events` or `artifacts` rows by hand. Never delete `data/kbos.sqlite`.
4. If the failure is a bug, add a test reproducing it before fixing.
