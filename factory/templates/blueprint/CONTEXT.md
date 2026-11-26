# factory/templates/blueprint/ — a business-process blueprint, for any workspace

## Purpose
The same five documents the `business-blueprint` team writes (factory/config/teams/business-blueprint.yaml, M36),
as blank templates for a workspace without KBOS. Copy the folder next to your code and fill it in order.

## File map
| File | Owns |
|---|---|
| `README.md` | the order to fill them in, and the prompts that help |
| `problem.md` | who has the problem, today, success you can measure, constraints, non-goals |
| `workflows.md` | the main journeys, the business rules, what happens when each step fails |
| `architecture.md` | two designs compared, the recommendation, and when the other one becomes worth it |
| `data-model.md` | entities, relationships, who owns and may change each, retention |
| `decisions.md` | one section per choice: Choice / Why / Trade-off / Revisit when, then open questions |

## Invariants
- Keep these in the same repository as the code: they are shared context for you and your AI tools.
- `decisions.md` keeps the shape `kbos blueprint import` reads, so it can move into KBOS later.

## Work here (the contract)
- **Load:** this file, then the one template you will copy.
- **Skip:** `../next-yes/`, `../spec/`, `../troubleshooting/`, `../vault/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Copy the template to where the new thing lives; never fill a template in place.
    2. Changing a template changes every future copy: check one existing copy still makes sense.
    3. Run `python ops/scripts/check_icm.py`.
- **Outputs:** a copy somewhere else (or one improved template).
- **Human check:** The owner opens one fresh copy: every placeholder is obvious, and nothing personal is in the template.
