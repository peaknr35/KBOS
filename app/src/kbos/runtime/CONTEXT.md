# runtime/ — the execution engine (director + workers)

## Purpose
Turn a goal into a verified, cited deliverable through durable tasks a background worker executes.
Rules and rationale: `docs/runtime.md`. Stage contracts: `factory/workflows/deep-research/`.

## Start here
- `scheduler.py` — create/plan runs, claim tasks with leases, execute, advance (approval → research → write → verify →
  repair/blocked/done), answer (feedback on a held report → revise), `revise_run`, cancel, retry, workers board.
- `turn_loop.py` — the visible loop: compile context → one JSON action → validate → (approve) → execute → checkpoint.

## File map
| File | Owns |
|---|---|
| `ctx.py` | `TaskCtx` (durable vs ephemeral backing), `NeedsInput` |
| `roles.py` | director / researcher / coder / analyst / writer / verifier task text + post-checks; `merge_evidence`; dependent workers start from teammates' evidence (`_with_teammates`) |
| `schemas.py` | validate against `factory/contracts/`, coerce near-misses, spec markdown ⇄ dict (`**Done when:**`, `**Rubrics:**`), `delegatable()` dispatch gate |
| `rubrics.py` | `factory/rubrics/*.md` as grading specs: `kbos grade`, the verifier's rubric block, publish-safety `hold` |
| `personas.py` | load/save `factory/config/agents/*.yaml` |
| `worker.py` | `kbos worker`: claim ≤ max_parallel, heartbeat, stop on cancel |
| `research.py` | stateless `research_stream` (public mode, Cloud Run) using the same roles |
| `director.py` | `brainstorm()` — idea → spec markdown, no run |
| `claude_code.py` | optional researcher executor (`[runtime] executor = "claude-code"`): headless `claude -p` in `data/runs/<id>/`, no Bash |
| `events.py` / `artifacts.py` | event log (SSE source) / stage outputs as files in `data/runs/<id>/` |
| `monitor.py` | `kbos monitor` terminal view |

## Crew (M12)
An approved spec's `## Crew` (`- label [role] (after: a, b): brief`, ≤ `runtime.max_workers`) becomes one task per
worker with `depends_on` = its `after` labels, so independent workers run in parallel (`max_parallel_tasks`, default 4);
no crew = one researcher per question. The writer merges every worker's evidence. `[roles.<role>]` picks provider/model
per role (`TaskCtx.model` → the turn loop). Each finished/failed run leaves a lesson memory (source `lesson`, trust medium).

## Invariants
- A task runs only when all `depends_on` tasks are `done` and their artifacts are committed.
- Workers never spawn workers; only `scheduler._advance/_repair` create tasks (max 1 repair cycle by default).
- Every model call has a saved manifest; every tool call goes through `ToolRegistry.check`.
- Browser disconnect never cancels a durable run. `cancel_run` is the only cancel.
- Deterministic citation failures override the verifier model's verdict.
- The verifier also checks reasoning: `logic` / `causal` issues fail a report, `assumption` issues alone never do. A passed report
  gets a "What this rests on" section (conclusion, assumptions, flips_if) saved as a new report version (`scheduler._rests_on`).

## Verify
`pytest quality/tests/integration/test_runtime.py quality/tests/integration/test_runs_api.py`
Skip: `app/web/`, `knowledge/chunking.py`.
