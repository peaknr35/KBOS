# Stage 06 — Plan the rebuild

One job: decide how the rebuild will be built (stack, schema, API). No code in this stage.

## Inputs
| Layer | Path | Sections | Why |
|---|---|---|---|
| 4 | `../04_understand/output/ARCHITECTURE.md` | all | what exists |
| 4 | `../04_understand/output/SPEC.md` | all | behaviour to support |
| 4 | `../04_understand/output/DEPENDENCIES.md` | all | what to keep or swap |
| 4 | `../03_recon/output/data-model.md` (optional) | all | observed fields |
| 3 | `../../_config/stack.md` | all | your default stack |
| 3 | `../../_config/style.md` | all | your conventions |

## Process
1. Agent writes the plan in your stack, not the source's.
2. Ask before departing from `_config/stack.md`.

## Outputs
| Path | What |
|---|---|
| `output/architecture.md` | stack with reasons, module layout, commands |
| `output/schema.md` (optional) | tables or models |
| `output/api.md` (optional) | endpoints or commands |

## Human check
- Manual mode: review the plan. Changing the stack here is free; after stage 07 it's a rewrite.
