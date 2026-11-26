# app/src/kbos/evals — eval runner

| File | Owns |
|---|---|
| `runner.py` | Loads `quality/evals/cases/*.yaml` (memory steps: remember (scope/source), observe, correct, forget, new_session, build_claims, save_capsule / load_capsule / revoke_capsule), runs each (and each of its `variants`) in an isolated temp database, scores, stores `eval_runs`/`eval_results`, diffs vs the previous run, prints the report; `headline` + `HEADLINE` = the one KBOS score per run (`summary.score`) |
| `scoreboard.py` | the model value scoreboard (M50): newest run per model (pass rate, $ per task, pass rate per $, output tokens per task), real use per role (30 days, 👍 rate), `recommend` (cheapest within 5 points of the best priced/local), `use_model` → settings; `kbos eval compare`, `kbos models score|use`, `/api/evals/scoreboard` |
| `portability.py` | the M68 portability test: paste summary vs capsule vs whole snapshot, all written by one local model; constraints kept, tokens, broken constraints, re-asks, the fixed verdict (`ops/benchmarks/run_portability.py`) |
| `golden.py` | your golden set (`data/evals/golden.yaml`, private): real questions answered from your real library (no web, nothing written), graded on right document, facts, abstention; `kbos eval golden draft|add|list`, `kbos eval run --golden` |
| `graders.py` | Deterministic checks: cites, abstains, contains, not_contains, first_contains (top recalled memory), not_matches, no_secret_leak, max_tokens, actions, equals, stages, verdict; and for variants `changes_from_base` / `same_as_base` |

New case *type* → add a branch in `runner._run_case` + a case file. New grader → `graders.grade` + document it in `quality/evals/CONTEXT.md`.
Verify: `kbos eval run` (stub provider passes all cases).

## Work here (the contract)
- **Load:** this file, then `runner.py` around `_run_case` for a new case type, or `graders.py` for a new check.
- **Skip:** `quality/evals/cases/` as a whole (open one case by name); `scoreboard.py`, `portability.py`, `golden.py` unless the task is theirs.
- **Process:**
    1. A new behaviour is a new case file in `quality/evals/cases/`, not runner code. Only a new *kind* of case touches `_run_case`.
    2. Graders are code checks (contains, equals, cites…): no LLM grader.
    3. The sandbox pins its own settings (`_sandbox`): never read the owner's `settings.toml`. Run `kbos eval run --provider stub --strict`.
- **Outputs:** a case file, or one runner branch or grader plus a case that uses it.
- **Human check:** The owner reads the run's last line: all pass, and no REGRESSED case versus the last run.
- **System role:** The system's main balancing loop on behaviour: a change that breaks a promise turns a case red. It only runs when someone runs it (no CI). The sandbox once inherited the owner's settings, so results changed when they did; pinned 2026-11-10.
