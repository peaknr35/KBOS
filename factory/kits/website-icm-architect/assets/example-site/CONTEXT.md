# Brew & Bite — the build pipeline

The build in one line: brief it → map it → set the factory → build features in order → launch.

## Stages

| Stage | Job | Reads | Writes | Human check |
|---|---|---|---|---|
| `00_brief` | pin down what & why | the idea | `brief.md` | owner agrees |
| `01_ia` | map pages & flows | brief | `sitemap.md`, `flows.md` | flows match reality |
| `_design-system` | set the look once | brief, ia | `tokens.md`, `components.md`, `voice.md` | brand feels right |
| `_data-model` | set the data once | brief, ia | `entities.md`, `api-contracts.md`, `roles.md` | covers every flow |
| `features/01-auth` | login + roles | factory | code → `product/` | log in as each role |
| `features/02-menu` | browse the menu | factory | code → `product/` | menu renders, filters work |
| `features/03-orders` | cart + pay + live orders | factory | code → `product/` | place a paid test order |
| `features/04-admin-dashboard` | day's numbers | factory | code → `product/` | numbers match test orders |
| `04_launch` | ship it | running app | `env.md`, deploy | site reachable, QA clean |

Factory (every feature reads it): `_design-system/`, `_data-model/`.
Product (grows as you build): `product/`.

## Build order & status

Order is auth → menu → orders → dashboard (each depends on the ones before). A feature's status is its `spec.md` frontmatter:
`planned` → `specced` → `built` → `verified`.

**Current status is a scan of `features/*/spec.md`:**
- `01-auth`: **verified**
- `02-menu`: **verified**
- `03-orders`: **built** (awaiting the human check — placing a real Stripe test order)
- `04-admin-dashboard`: **planned** (next to build)

The site is done when all four are `verified` and `04_launch/` passes.

## Work here (the contract)
- **Load:** this file, then the kit's own `SKILL.md` or `START-HERE.md`, which says when each file here is read. If the task is in a subfolder (`00_brief/`, `01_ia/`, `04_launch/`, `_data-model/`, `_design-system/`…), read that folder's guide next and stop reading here.
- **Skip:** `../example-intake/`, `../templates/`; anything this guide doesn't name.
- **Process:**
    1. Change the kit here (the source), keeping stand-in names only.
    2. Rebuild the plugin: `kbos connect claude-code --plugin`.
    3. Run the kit's own example once.
- **Outputs:** one changed kit file; run outputs never go here (copy the kit out first).
- **Human check:** The owner runs the kit's example and stops at each review point it names.
