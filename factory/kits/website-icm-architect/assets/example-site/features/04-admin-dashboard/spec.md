---
feature: admin-dashboard
status: planned
route: /dashboard
roles: [OWNER]
entities: [Order, OrderItem, MenuItem]
---

# Owner dashboard

One job: the owner sees today's order count, revenue, and top items.

## User flow
1. Owner logs in → `/dashboard`.
2. Sees today's order count, revenue, and top 5 items.

## Acceptance criteria
- [ ] Three stat tiles: orders today, revenue today, average order value.
- [ ] Top-5 items table for today.
- [ ] OWNER-only (customer/staff blocked).
- [ ] loading + empty-day states.

## Data
- Reads: Order, OrderItem, MenuItem (today only). Writes: none.

## API
GET `/api/dashboard/today` (OWNER).

## UI
Stat tile, Table from the design system.

## Human check
Place two test orders; open `/dashboard` as owner; confirm the numbers match.
