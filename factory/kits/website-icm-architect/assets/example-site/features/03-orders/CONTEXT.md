# features/03-orders — cart, pay, live queue

One job: turn a cart into a paid order that appears live in the staff queue.

## Inputs
- Working (this feature): spec.md
- Reference (factory): ../../_data-model/entities.md (Order, OrderItem, MenuItem, User)
- Reference (factory): ../../_data-model/api-contracts.md (POST /api/orders, GET/PATCH /api/orders*, Stripe webhook, Socket.io events)
- Reference (factory): ../../_data-model/roles.md (customer places; staff advance)
- Reference (factory): ../../_design-system/components.md (Dialog, Button, Badge, Table), tokens.md

Do NOT load: dashboard, menu editor internals.

## Process
1. Cart state (client) → POST /api/orders creates Order(NEW) + Stripe checkout.
2. Stripe webhook confirms payment; server emits `order:new` to `/staff`.
3. `/orders/:id` subscribes to `order:status`; shows the live pill.
4. `/staff` lists NEW/MAKING orders; PATCH status advances them, emits back.

## Outputs
- Code → ../../product/ (order routes/controller, Stripe, sockets, `/cart`, `/orders/:id`, `/staff`)
- spec.md `status: built` → `verified` after the human check

## Human check
Place a Stripe **test** order end to end; confirm it appears on `/staff` live and the customer sees the status advance.
