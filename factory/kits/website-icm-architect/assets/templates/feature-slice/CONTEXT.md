# features/{NN-name} — {the job in five words}

One job: {the single capability this slice delivers}.

## Inputs
- Working (this feature): spec.md
- Reference (factory): ../../_design-system/tokens.md, ../../_design-system/components.md
- Reference (factory): ../../_data-model/entities.md  ({name the exact entities})
- Reference (factory): ../../_data-model/api-contracts.md  ({name the exact endpoints})
- Reference (factory): ../../_data-model/roles.md  ({the roles this feature gates on})

Do NOT load: other slices, marketing copy, unrelated entities, or the whole schema.

## Process
1. Read spec.md — the flow and acceptance criteria.
2. Build the API from api-contracts.md, touching only the named entities.
3. Build the UI from components.md + tokens.md — no new colors, no ad-hoc components.
4. Handle loading / empty / error / success.
5. Guard API and UI by role per roles.md.

## Outputs
- Code → ../../product/{where it lands}
- Set spec.md frontmatter `status: built`, then `verified` after the human check.

## Human check
{One concrete act in the running app that accepts this feature.}
