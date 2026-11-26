# {NN}_{stage-or-feature-name} — {the job in five words}

One job: {the single thing this stage/feature does}.

## Inputs
- Working (this unit): spec.md   {or the prior stage's output}
- Reference (factory): ../../_design-system/{tokens.md, components.md}
- Reference (factory): ../../_data-model/entities.md  ({name the exact entities — e.g. Order, OrderItem, User})
- Reference (factory): ../../_data-model/api-contracts.md  ({name the exact endpoints})

Do NOT load: other feature slices, marketing copy, unrelated entities, or the whole schema — only what's named above.

## Process
1. {Read the spec / inputs.}
2. {Build the API from api-contracts.md, touching only the named entities.}
3. {Build the UI from components.md + tokens.md — no new colors, no ad-hoc components.}
4. {Handle loading / empty / error / success states.}
5. {Guard by role per roles.md.}

## Outputs
- Code → ../../product/{where it lands}
- Update this unit's frontmatter: `status: built`

## Human check
{One concrete act in the running app: "add two items, place the order, confirm it shows in the staff view with the right total." Edit the spec and rebuild if wrong — cheaper now than after integration.}
