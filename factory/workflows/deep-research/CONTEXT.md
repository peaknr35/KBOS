# deep-research — goal → spec → evidence → report → verified report

## Stages
| # | Stage | Role | Reads | Writes (artifact kind) | Human gate |
|---|---|---|---|---|---|
| 01 | `stages/01-scope` | director | goal, memory (answer profile) | `spec` (markdown) | approve/edit spec (if `require_spec_approval`) |
| 02 | `stages/02-retrieve` | researcher ×N (≤2 parallel) | approved spec, one question | `evidence` | — |
| 03 | `stages/03-write` | writer | spec + merged evidence | `report` (+ optional `html`) | — |
| 04 | `stages/04-verify` | verifier | spec + report + cited evidence | `verification` | blocked → accept or not |

Repair: verifier fails → one bounded repair (`max_repairs`): missing evidence → extra researcher + rewrite; writing
defect → rewrite. Still failing → run `blocked` with a question.

## Shared references
- `references/evidence-rules.md` — what counts as evidence, how to cite, how to treat conflicts. Loaded by stages 02–04.

## Machine contract
`workflow.yaml` (stage order, roles, schemas in `factory/contracts/`).

## Work here (the contract)
- **Load:** this file, then the one file the task names. If the task is in a subfolder (`references/`, `stages/`), read that folder's guide next and stop reading here.
- **Skip:** `../memory-loop/`; anything this guide doesn't name.
- **Process:**
    1. Copy the nearest existing file as the starting point; keep its shape.
    2. No secrets here: name the env var; the value lives in `.env`.
    3. Run `kbos doctor` (and the eval or test this guide names), and read the rows for what you changed.
- **Outputs:** one config, rule or stage file.
- **Human check:** The owner reads the changed file and the doctor row: the system now behaves as the file says.
