# .github/workflows/ — what GitHub runs

| File | Runs on | Does |
|---|---|---|
| `ci.yml` | every push and pull request | lint, tests, evals (offline model), ICM check, secret scan, dashboard build, first answer on three OSes |
| `ai-review.yml` | pull requests | the AI review that fails closed + the sign-off for sensitive paths (setup: `../CONTEXT.md`) |
