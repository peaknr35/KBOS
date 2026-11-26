# Brew & Bite — pickup ordering

A neighborhood cafe's website: browse the menu, order for pickup, pay online; staff see live orders; the owner sees the day's numbers.

Built on ICM: folders carry the build order, hierarchy carries context, files carry every decision. To build a feature, load its contract + the factory it names — never the whole site. The structure is the documentation.

## What this is
- **Stack:** React + React Router + Tailwind + shadcn/ui · Node/Express · Prisma + Postgres · Better Auth · Stripe. See `decision-log.md`.
- **Form:** Feature Umbrella (feature slices over a shared factory).
- **North star:** `00_brief/brief.md`.

## Where things live

| Folder | What it holds |
|---|---|
| `00_brief/` | who/what/why, scope, definition of done |
| `01_ia/` | sitemap + primary flows |
| `_design-system/` | FACTORY: tokens, components, voice — written once |
| `_data-model/` | FACTORY: entities, api-contracts, roles — written once |
| `features/` | one slice per feature; each has `CONTEXT.md` + `spec.md` |
| `04_launch/` | env/secrets checklist, QA walk, deploy |
| `product/` | the app code (see `product/POINTER.md`) |
| `_templates/feature-slice/` | the stamp for a new feature |

## Route by what you're doing

| If you want to… | Go to | Then stop at |
|---|---|---|
| understand the site | `00_brief/brief.md` | — |
| build/fix login & roles | `features/01-auth/CONTEXT.md` | run it, accept it |
| build/fix the menu | `features/02-menu/CONTEXT.md` | run it, accept it |
| build/fix ordering & pay | `features/03-orders/CONTEXT.md` | run it, accept it |
| build the owner dashboard | `features/04-admin-dashboard/CONTEXT.md` | run it, accept it |
| change a color/component | `_design-system/` (one home) | every feature inherits it |
| change an entity/endpoint | `_data-model/` (one home) | features touching it rebuild |
| know what's built | scan `features/*/spec.md` frontmatter | report status |
| launch | `04_launch/CONTEXT.md` | env set, QA clean, deployed |

## The one rule

Build one feature, run it, let a person accept it — *then* the next. Every color, entity, and role has one home in the factory; features link, never copy.
