---
feature: {kebab-name}
status: planned      # planned → specced → built → verified
route: /{path}
roles: [{who can use it}]
entities: [{Entity, Entity}]   # exact names from _data-model/entities.md
---

# {Feature name}

One job: {what this feature lets a user do, in one line}.

## User flow
{Screen by screen, what the user does. Number the steps.}
1. {…}
2. {…}

## Acceptance criteria
- [ ] {concrete, testable — "customer can add ≥1 item and see a running total"}
- [ ] {…}
- [ ] loading / empty / error / success states all exist
- [ ] guarded by role: {who}

## Data
- Reads: {entities/fields, from `_data-model/entities.md`}
- Writes: {entities/fields}
- New fields needed: {add them to the data model first, or "none"}

## API
{The endpoints from `_data-model/api-contracts.md` this feature uses. If a new one is needed, add it to api-contracts.md first.}

## UI
- Screens/components: {from `_design-system/components.md`}
- New components needed: {add to the design system first, or "none"}

## Human check
{The one thing a person does in the running app to accept this feature.}
