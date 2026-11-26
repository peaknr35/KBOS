# {Site name}

{One sentence: what this site is, who it's for, and what it does.}

Built on ICM: folders carry the build order, hierarchy carries context, files carry every decision and spec. The structure is the documentation — if something needs explaining, it goes in that folder's `CONTEXT.md`, not in your head or a chat. To build a feature, load its contract + the factory it names — never the whole site.

## What this is
- **Stack:** {frontend / backend / db / auth / payments — see `_design-system/stack.md`}
- **Form:** {Site Pipeline | Feature Umbrella | Page Library | Content Bundle | Site Map}
- **North star:** `00_brief/brief.md`

## Where things live

| Folder | What it holds |
|---|---|
| `00_brief/` | who/what/why, success criteria, scope |
| `01_ia/` | sitemap, roles, primary flows |
| `_design-system/` | FACTORY: brand, tokens, components, voice — written once |
| `_data-model/` | FACTORY: entities, schema, API contracts, roles — written once |
| `features/` | one slice per feature — each a copy of `_templates/feature-slice/` |
| `03_integration/` | wiring across slices: nav, guards, real-time, payments |
| `04_launch/` | env/secrets, QA walk, deploy, definition of done |
| `product/` | the actual app code |
| `_templates/` | blank stamps — a new feature is a copy, not a blank folder |

## Route by what you're doing

| If you want to… | Go to | Then stop at |
|---|---|---|
| understand the site | `00_brief/brief.md` | — |
| build feature X | `features/{NN-x}/CONTEXT.md` | human runs it and accepts |
| change a color / component | `_design-system/` (one home) | every feature inherits it |
| change an entity / endpoint | `_data-model/` (one home) | features that touch it rebuild |
| add a new feature | copy `_templates/feature-slice/` → `features/` | write its spec first |
| know what's built | scan `features/*/spec.md` frontmatter + `product/` | report status |
| launch | `04_launch/CONTEXT.md` | env set, QA clean, deployed |

## The one rule

Build one feature, run it, let a person accept it — *then* the next. Nothing moves forward on unreviewed output. Every color, entity, and role has exactly one home in the factory; features link, never copy.
