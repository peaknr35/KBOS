# features/{NN-name} — {job in five words}

One job: {the single capability}.

## Inputs
- Working (this feature): spec.md
- Reference (factory): ../../_design-system/tokens.md, ../../_design-system/components.md
- Reference (factory): ../../_data-model/entities.md ({exact entities})
- Reference (factory): ../../_data-model/api-contracts.md ({exact endpoints})
- Reference (factory): ../../_data-model/roles.md ({roles gated})

Do NOT load: other slices.

## Process
1. Read spec.md.
2. Build API from api-contracts.md, only the named entities.
3. Build UI from components.md + tokens.md — no new colors/components.
4. Handle loading / empty / error / success; guard by role.

## Outputs
- Code → ../../product/
- spec.md `status: built` → `verified` after the human check.

## Human check
{one concrete act in the running app}
