---
feature: orders
status: built
route: /cart
roles: [CUSTOMER, STAFF, OWNER]
entities: [Order, OrderItem, MenuItem, User]
---

# Ordering & live queue

One job: cart → Stripe pay → order lands live in the staff queue and the customer watches it.

## User flow
1. Add menu items to cart → `/cart`.
2. Log in if needed, then "Pay & order" (Stripe checkout).
3. On payment, order is created and the customer lands on `/orders/:id`.
4. Staff at `/staff` see it appear live and advance NEW → MAKING → READY.
5. Customer's status pill updates live.

## Acceptance criteria
- [x] Cart add/remove/qty with running total.
- [x] Stripe checkout; order created only on confirmed payment (webhook).
- [x] `/staff` shows live orders; status advances and emits back.
- [x] `/orders/:id` reflects status in real time.
- [ ] **Human check pending:** a real Stripe test order, end to end.
- [x] loading / empty-cart / payment-error states.

## Data
- Reads: MenuItem. Writes: Order, OrderItem.

## API
POST `/api/orders`, GET `/api/orders/:id`, GET `/api/orders?status=`, PATCH `/api/orders/:id/status`, POST `/api/stripe/webhook`; Socket.io `order:new` / `order:status`.

## UI
Dialog (cart), Button, Badge (status), Table (staff queue) from the design system.

## Human check
Place a Stripe test order; confirm it appears on `/staff` live and the customer sees status advance. Then set `status: verified`.
