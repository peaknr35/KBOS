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
| `grants.py` | access that ends (M65): more computer or connector access for one written job; ends at its time limit, when its run finishes, or when you end it; `effective` level checked by `ToolRegistry.computer_ok` |
| `ctx.py` | `TaskCtx` (durable vs ephemeral backing), `NeedsInput` |
| `roles.py` | director / researcher / coder / analyst / writer / verifier task text + post-checks; `merge_evidence`; dependent workers start from teammates' evidence (`_with_teammates`) |
| `schemas.py` | validate against `factory/contracts/`, coerce near-misses, spec markdown ⇄ dict (`**Done when:**`, `**Rubrics:**`), `delegatable()` dispatch gate |
| `rubrics.py` | `factory/rubrics/*.md` as grading specs: `kbos grade`, the verifier's rubric block, publish-safety `hold` |
| `personas.py` | load/save `factory/config/agents/*.yaml`; a run's persona now applies to every role it fits |
| `specialists.py` | specialist catalog (shipped `factory/config/specialists/` + imported `data/specialists/`): `import_folder`, `catalog`, `set_star`, `set_role`, the director's `digest`, the capped `lens` block; crew lines name one as `[role @slug]` |
| `teams.py` | team templates (saved swarms, M26): load shipped `factory/config/teams/` + yours in `data/teams/`, `render` a team + vars into an approved spec whose crew is the seats (specialist, seat model, deliverable files), `launch`, `new_team`; the Station view (M28: `station`, `save_station` → your copy in `data/teams/`, seat `tools` grants checked by `grant_ok`, hallways in order, no circles); schedules (`set_schedule`, `tick`, `team_loop`: once per slot, skip under the daily cap or while busy) |
| `blueprint.py` | import a business-blueprint run (M36): `decisions.md` → draft decisions you confirm, its open questions → unknowns; idempotent |
| `codecheck.py` | the compiler gate (M39): code a worker wrote (Python compile + ruff errors, `node --check`, JSON / YAML / TOML; UI files through `designcheck`, M44) is checked when it answers; errors go back with file and line, at most twice; nothing that builds runs unasked |
| `loop.py` | The KBOS Loop (M27): `create_loop` (builder ≠ judge, enforced), one durable `loop` task: builder drafts → judge JSON 0-100 + issues (validated, resent once) → notes back to the builder, until pass / rounds / stall / budget; every round in the run's `files/`, the final in the vault's `loops/`; `detail` for the screen |
| `council.py` | the council: seats, roster, private lenses, one durable `council` task (brief → board → 3 rounds → verdict, checkpointed), `score()` (bands, ruin / one-way-door caps, spread, confidence), quote checks, decision record |
| `worker.py` | `kbos worker`: claim ≤ max_parallel, heartbeat, stop on cancel |
| `research.py` | stateless `research_stream` (public mode, Cloud Run) using the same roles |
| `spec.py` | `kbos spec` (M42): idea → constitution → spec → plan → tasks, one editable file each in `data/specs/<id>/`; tasks with dependencies and 1-10 complexity; `split`; `to_board` makes cards that wait for their dependencies |
| `debt.py` | the debt ledger (M44): shortcuts agents took on purpose (`record_debt`), `kbos debt list|resolve` |
| `designcheck.py` | the design gate (M44): .ts/.tsx/.jsx/.html/.css an agent writes are checked (alt text, clickable divs, icon-only buttons, removed focus, text under 11px, UI built from HTML text such as innerHTML); `kbos design check` |
| `director.py` | `brainstorm()` — idea → spec markdown, no run |
| `claude_code.py` | optional researcher executor (`[runtime] executor = "claude-code"`): headless `claude -p` in `data/runs/<id>/`, no Bash |
| `events.py` / `artifacts.py` | event log (SSE source) / stage outputs as files in `data/runs/<id>/`; each artifact records its `inputs` (id + hash, M67), `supersede` marks what was made from a replaced one stale (kept, never deleted or rerun), `relationship` checks inputs are still current, `stale(run_id)` |
| `monitor.py` | `kbos monitor` terminal view |

## M67 in the runtime
- **Checks by tier** (`check` events): structure (`turn_loop` validate), relationship (`scheduler._relationship`: inputs
  replaced mid-task → the result is kept but stale), outcome (the verifier). A rerun of a task, or a repair naming the
  task it `replaces`, supersedes the old result; `artifact_stale` events; `run_detail()["stale"]`.
- **Verifier**: issue types `scope` (the parent check against the spec and its out-of-scope list) and `missing_output`;
  an optional honest `close` (observed / inferred / residual binned `verification` or `irreducible`); `_rests_on` writes
  residuals into the report as "Not yet checked".
- **Context packs**: writer, verifier and `_with_teammates` get evidence whole, or a pack past half the model's window
  (`context/pack.fit`).
- **Routing by task shape**: seat model → `[routes]` (a seat's `shape:`) → `[roles.<role>]` → run → persona → default.
- **Council**: options that lost become counterfactual notes after the council artifact is saved (`_counterfactuals`).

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

## Work here (the contract)
- **Load:** this file, then the one module (`scheduler.py` for claiming and leases, `turn_loop.py` for a worker's turn, `teams.py`, `council.py`).
- **Skip:** `app/web/`, `knowledge/chunking.py`, `memory/` internals.
- **Process:**
    1. Reproduce in `test_runtime.py` (dead worker, budget, approval…).
    2. Change the module; claims use `tx(conn, immediate=True)`.
    3. Run Verify.
- **Outputs:** code plus a test.
- **Human check:** The owner checks that a stuck or failed run shows up in Today with a next step, and never silently retries forever.
- **System role:** Holds the runs, tasks and approvals stocks. Closed loops: lease reclaim (60 s), retry (3 attempts), budget pause. Open: approvals wait for the owner with no expiry.

## Verify
`pytest quality/tests/integration/test_runtime.py quality/tests/integration/test_runs_api.py`
Skip: `app/web/`, `knowledge/chunking.py`.
