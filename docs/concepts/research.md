# Research runs

For goals bigger than one question ("compare the three vendors and write a recommendation").

## The pipeline
1. **Scope**: the director turns your goal into a spec: questions, crew, budget. By default it waits for your approval
   (edit the spec, then approve). `kbos brainstorm "<goal>"` writes the spec to a file you can edit first.
2. **Retrieve**: up to four workers (researcher, coder, analyst) work in parallel, each on one question, each with only
   the context it needs. Workers that depend on another start with its evidence.
3. **Write**: the writer merges the evidence into a report (or a single-file HTML page) with `[S#]` citations.
4. **Verify**: the verifier checks that every citation supports its claim.

Each stage's contract is a file you can read and edit: `factory/workflows/deep-research/stages/*/CONTEXT.md`.

## Durable and visible
Runs live in the database, so closing the browser or crashing doesn't lose them; a stuck task is retried. Watch
live on the Research and Workers screens or with `kbos monitor <run-id>`. Each role can use its own model
(`[roles.<role>]` in settings), e.g. a strong director and cheap researchers.

## Tools and approvals
Workers can search your knowledge and the web, use the calendar, run code in the no-internet sandbox, call HTTP
APIs, read and write spreadsheets, query SQLite, and use plugins (GitHub, HubSpot, Shopify, Gmail drafts).
**Anything that changes the outside world waits for your approval** (`factory/config/policies/permissions.yaml`,
plugin manifests). Answer with `kbos answer <run-id> approve` or in the dashboard.

Every finished run leaves a lesson in memory (medium trust). Code: `app/src/kbos/runtime/`, `app/src/kbos/tools/`.
