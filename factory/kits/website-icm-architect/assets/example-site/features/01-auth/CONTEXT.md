# features/01-auth — login and roles

One job: let people sign up / log in, and gate everything by role.

## Inputs
- Working (this feature): spec.md
- Reference (factory): ../../_data-model/roles.md (CUSTOMER / STAFF / OWNER)
- Reference (factory): ../../_data-model/entities.md (User)
- Reference (factory): ../../_design-system/components.md (Button, Input, Toast), ../../_design-system/tokens.md

Do NOT load: menu, orders, or dashboard slices.

## Process
1. Wire Better Auth (email + Google) against the User entity.
2. Session middleware exposes `role`; add `requireRole()` guard for Express routes.
3. Build `/login` from Input + Button; show errors via Toast in the voice of voice.md.
4. Frontend route guard hides staff/owner routes from customers.

## Outputs
- Code → ../../product/ (backend auth + middleware, frontend `/login` + guards)
- spec.md `status: verified`

## Human check
Log in as each of the three roles; confirm a customer cannot reach `/staff` or `/dashboard`.
