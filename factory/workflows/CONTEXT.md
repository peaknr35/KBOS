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

## Work here (the contract)
- **Load:** this file, then the one file the task names. If the task is in a subfolder (`deep-research/`, `memory-loop/`), read that folder's guide next and stop reading here.
- **Skip:** `../config/`, `../contracts/`, `../kits/`, `../playbooks/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Copy the nearest existing file as the starting point; keep its shape.
    2. No secrets here: name the env var; the value lives in `.env`.
    3. Run `kbos doctor` (and the eval or test this guide names), and read the rows for what you changed.
- **Outputs:** one config, rule or stage file.
- **Human check:** The owner reads the changed file and the doctor row: the system now behaves as the file says.
