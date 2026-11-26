# .github/workflows/ — what GitHub runs

| File | Runs on | Does |
|---|---|---|
| `ci.yml` | every push and pull request | lint, tests, evals (offline model), ICM check, secret scan, dashboard build, first answer on three OSes |
| `ai-review.yml` | pull requests | the AI review that fails closed + the sign-off for sensitive paths (setup: `../CONTEXT.md`) |

## Work here (the contract)
- **Load:** this file, then the one script or config the task names.
- **Skip:** everything outside this folder; anything this guide doesn't name.
- **Process:**
    1. Scripts are read-only checks or builds unless this guide says otherwise; say what a script writes.
    2. Never push, publish or deploy from a script without the owner asking.
    3. Run the script once on this repo and read its output.
- **Outputs:** one script or config, and its row in this guide.
- **Human check:** The owner runs the command in this guide and reads what it reports.
