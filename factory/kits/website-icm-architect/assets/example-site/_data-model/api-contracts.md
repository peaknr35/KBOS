# API contracts

| Method | Path | Role | Request | Response |
|---|---|---|---|---|
| GET | `/api/menu` | any | — | `MenuItem[]` |
| POST | `/api/menu` | OWNER | `{name, description, priceCents, category, available}` | `MenuItem` |
| PATCH | `/api/menu/:id` | OWNER | partial `MenuItem` | `MenuItem` |
| POST | `/api/orders` | CUSTOMER | `{items:[{menuItemId, qty}]}` | `{orderId, stripeCheckoutUrl}` |
| GET | `/api/orders/:id` | owner-of / STAFF / OWNER | — | `Order` + items |
| GET | `/api/orders?status=` | STAFF / OWNER | — | `Order[]` |
| PATCH | `/api/orders/:id/status` | STAFF / OWNER | `{status}` | `Order` |
| POST | `/api/stripe/webhook` | (Stripe sig) | Stripe event | 200 |
| GET | `/api/dashboard/today` | OWNER | — | `{orderCount, revenueCents, topItems[]}` |

Real-time: server emits `order:new` and `order:status` over Socket.io to the `/staff` room and the order's customer.
