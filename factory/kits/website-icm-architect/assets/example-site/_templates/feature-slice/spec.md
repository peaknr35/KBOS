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

## Acceptance criteria
- [ ] {concrete, testable}
- [ ] loading / empty / error / success states exist
- [ ] guarded by role: {who}

## Data
- Reads / Writes: {entities}

## API
{endpoints from ../../_data-model/api-contracts.md}

## UI
{components from ../../_design-system/components.md}

## Human check
{the one act that accepts this feature}
