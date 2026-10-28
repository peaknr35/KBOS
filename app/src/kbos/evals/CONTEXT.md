# app/src/kbos/evals — eval runner

| File | Owns |
|---|---|
| `runner.py` | Loads `quality/evals/cases/*.yaml`, runs each (and each of its `variants`) in an isolated temp database, scores, stores `eval_runs`/`eval_results`, diffs vs the previous run, prints the report |
| `golden.py` | your golden set (`data/evals/golden.yaml`, private): real questions answered from your real library (no web, nothing written), graded on right document, facts, abstention; `kbos eval golden draft|add|list`, `kbos eval run --golden` |
| `graders.py` | Deterministic checks: cites, abstains, contains, not_contains, not_matches, no_secret_leak, max_tokens, actions, equals, stages, verdict; and for variants `changes_from_base` / `same_as_base` |

New case *type* → add a branch in `runner._run_case` + a case file. New grader → `graders.grade` + document it in `quality/evals/CONTEXT.md`.
Verify: `kbos eval run` (stub provider passes all cases).
