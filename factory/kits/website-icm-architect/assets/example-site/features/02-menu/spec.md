---
feature: menu
status: verified
route: /
roles: [CUSTOMER, STAFF, OWNER]
entities: [MenuItem]
---

# Menu browsing

One job: browse the menu by category; owner can edit it.

## User flow
1. Land on `/`; see items grouped by category.
2. Sold-out items are visibly unavailable.
3. Owner opens the editor to add/edit/toggle items.

## Acceptance criteria
- [x] Menu loads and groups by category.
- [x] Unavailable items show a "sold out" badge and can't be added.
- [x] Owner can create / edit / toggle items; others cannot.
- [x] loading skeleton + empty-category state.

## Data
- Reads: MenuItem. Writes: MenuItem (owner only).

## API
GET `/api/menu`; POST/PATCH `/api/menu` (OWNER).

## UI
Card, Badge, Button, Input from the design system.

## Human check
Toggle an item's availability as owner; confirm it greys out for a customer on `/`.
