# history/milestones/M74-bug-sweep/ — the 2026-11-13 bug sweep

## Purpose
The contract for fixing 24 reproduced bugs with a five-agent build (four builders, one fresh QA), and its record.

## File map
| File | Owns |
|---|---|
| `spec.md` | the contract: acceptance criteria, ownership, each bug and its fix, the interpretation register, approval |

## Work here (the contract)
- **Load:** `spec.md`.
- **Skip:** other milestones; `data/`.
- **Process:** change the contract only with the owner's approval; a new version gets a new section, never a silent edit.
- **Outputs:** the approved contract and, after QA, its status.
- **Human check:** the owner approves the contract before any fix, and the merge after QA.
- **System role:** a balancing loop on defects: bugs found by scouts flow out as fixes, each held by a test that failed first.
