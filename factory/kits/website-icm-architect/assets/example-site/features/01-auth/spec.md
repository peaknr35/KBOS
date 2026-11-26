---
feature: auth
status: verified
route: /login
roles: [CUSTOMER, STAFF, OWNER]
entities: [User]
---

# Auth & roles

One job: sign up / log in, and gate every protected route and view by role.

## User flow
1. Visitor clicks "Log in" → `/login`.
2. Email+password or Google.
3. On success, land back where they were; role is on the session.

## Acceptance criteria
- [x] Email and Google login work.
- [x] Sessions persist; logout works.
- [x] `requireRole()` guards protected API routes.
- [x] Customer cannot open `/staff` or `/dashboard` (UI + API).
- [x] loading / error states on the login form.

## Data
- Reads/writes: User (role defaults to CUSTOMER).

## API
Better Auth routes under `/api/auth/*`; `requireRole()` middleware for guarded routes.

## UI
Input, Button, Toast from the design system.

## Human check
Log in as customer, staff, owner; confirm the customer is blocked from `/staff` and `/dashboard`.
