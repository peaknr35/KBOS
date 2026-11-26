# Sitemap & flows

## Routes
| Route | Page | Who sees it |
|---|---|---|
| `/` | Menu (browse + add to cart) | everyone |
| `/cart` | Cart + checkout | customer |
| `/orders/:id` | Order status (live) | customer who placed it |
| `/login` | Login / sign up | anonymous |
| `/staff` | Live order queue | staff, owner |
| `/dashboard` | Day's numbers | owner |

## Primary flow — place an order
1. Land on `/`, browse menu by category.
2. Add items to cart → `/cart`.
3. Log in (or continue, then log in at pay).
4. Pay with Stripe → order created, status `NEW`.
5. Redirect to `/orders/:id`, watch status advance (`NEW → MAKING → READY`).
6. Staff at `/staff` see it appear live and advance it.

## Secondary flow — owner checks the day
Log in as owner → `/dashboard` → today's order count, revenue, top 5 items.
