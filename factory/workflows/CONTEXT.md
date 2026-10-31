# workflows/ — ICM pipeline templates the runtime executes

## Purpose
Each workflow is a folder of numbered stage contracts. The markdown tells a worker *what* its stage does;
`app/src/kbos/runtime` enforces order, tools, schemas, and budgets (ICM describes, Python enforces — ADR 0001).

| Workflow | Used by |
|---|---|
| `deep-research/` | `kbos dispatch`, `POST /api/runs`, `POST /api/research/stream` |
| `memory-loop/` | not executed as a pipeline: the specification of KBOS's cognitive loop (observe → validate), one contract per stage naming the exact functions and tables in `app/src/kbos/memory/` (M29) |

## Rules
- Templates only. Run outputs go to `data/runs/<run-id>/`, never in here.
- `workflow.yaml` is the machine-readable source for stage order and output schemas; stage `CONTEXT.md` is
  loaded verbatim into the worker's system prompt (keep each under ~300 words).
- Changing a stage contract changes `workflow_version` hashes recorded on every run (manifests), so old runs stay explainable.
