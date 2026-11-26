---
feature: {kebab-name}
status: planned      # planned → specced → built → verified
route: /{path}
roles: [{who}]
entities: [{Entity}]
---

# {Feature name}

One job: {what a user can do here}.

## User flow
1. {…}
2. {…}

## Acceptance criteria
- [ ] {concrete, testable}
- [ ] loading / empty / error / success states exist
- [ ] guarded by role: {who}

## Data
- Reads: {entities/fields}
- Writes: {entities/fields}
- New fields: {add to _data-model first, or "none"}

## API
{endpoints used, from _data-model/api-contracts.md}

## UI
- Components: {from _design-system/components.md}
- New components: {add to _design-system first, or "none"}

## Human check
{the one act that accepts this feature in the running app}
