# app/src/kbos/evals — eval runner

| File | Owns |
|---|---|
| `runner.py` | Loads `quality/evals/cases/*.yaml`, runs each in an isolated temp database, scores, stores `eval_runs`/`eval_results`, diffs vs the previous run, prints the report |
| `graders.py` | Deterministic checks: cites, abstains, contains, not_contains, not_matches, no_secret_leak, max_tokens, actions, equals, stages |

New case *type* → add a branch in `runner._run_case` + a case file. New grader → `graders.grade` + document it in `quality/evals/CONTEXT.md`.
Verify: `kbos eval run` (stub provider passes all cases).
