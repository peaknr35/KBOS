# features/04-admin-dashboard — the day's numbers

One job: show the owner today's order count, revenue, and top items.

## Inputs
- Working (this feature): spec.md
- Reference (factory): ../../_data-model/api-contracts.md (GET /api/dashboard/today)
- Reference (factory): ../../_data-model/entities.md (Order, OrderItem, MenuItem)
- Reference (factory): ../../_data-model/roles.md (OWNER only)
- Reference (factory): ../../_design-system/components.md (Stat tile, Table), tokens.md

Do NOT load: auth internals, the menu editor, order placement UI.

## Process
1. Backend aggregates today's Orders → count, revenueCents, top 5 items.
2. GET /api/dashboard/today behind requireRole(OWNER).
3. `/dashboard` renders three Stat tiles + a top-items Table; loading states.

## Outputs
- Code → ../../product/ (dashboard route/controller, `/dashboard` page)
- spec.md `status: built` → `verified` after the human check

## Human check
Place two test orders, open `/dashboard` as owner, confirm count/revenue/top items match.
