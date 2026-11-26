# Brief — Brew & Bite

## Who & what
- **Primary user:** a hungry local who wants coffee/food ready when they arrive.
- **Their top job:** browse the menu, order for pickup, pay, get a "ready" nudge.
- **Secondary users:** cafe staff (see and advance live orders), the owner (see the day's numbers).

## The one thing it must do well
Turn "I'm 10 minutes away and hungry" into a paid pickup order in under a minute.

## Must-have features (scope of this brief)
1. Auth with roles (customer / staff / owner).
2. Menu browsing with categories and availability.
3. Ordering: cart → Stripe pay → order lands in the live staff queue.
4. Owner dashboard: today's orders, revenue, top items.

## Explicitly out of scope (a later brief)
Delivery, loyalty points, table reservations, multi-location.

## Definition of done
- All four features `verified` (a person ran each and accepted it).
- Real Stripe test payment works end to end.
- Staff queue updates live when an order is placed.
- Deployed to a reachable URL; `.env.example` complete.
