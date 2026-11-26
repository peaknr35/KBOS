# features/02-menu — browse the menu

One job: show the menu by category, and let the owner edit it.

## Inputs
- Working (this feature): spec.md
- Reference (factory): ../../_data-model/entities.md (MenuItem)
- Reference (factory): ../../_data-model/api-contracts.md (GET/POST/PATCH /api/menu)
- Reference (factory): ../../_data-model/roles.md (OWNER edits)
- Reference (factory): ../../_design-system/components.md (Card, Badge, Button, Input), tokens.md

Do NOT load: auth internals, orders, dashboard.

## Process
1. GET /api/menu; render items as interactive Cards grouped by category.
2. `available: false` items show a muted "sold out" Badge, not addable.
3. Owner-only editor: POST/PATCH /api/menu behind requireRole(OWNER).
4. Loading skeletons; empty-category state in the voice of voice.md.

## Outputs
- Code → ../../product/ (menu routes/controller, `/` page, owner editor)
- spec.md `status: verified`

## Human check
Menu renders on `/`; toggle an item's availability as owner and confirm it greys out for customers.
