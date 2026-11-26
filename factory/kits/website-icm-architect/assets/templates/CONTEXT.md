# {Site name} — the build pipeline

The build in one line: {brief it → map it → set the factory → build features one by one → integrate → launch}.

## Stages

| Stage | Job | Reads | Writes | Human check |
|---|---|---|---|---|
| `00_brief` | pin down what & why | the description | `brief.md` | owner agrees this is the site |
| `01_ia` | map pages, roles, flows | brief | `sitemap.md`, `roles.md`, `flows.md` | flows match how users actually move |
| `_design-system` | set the look once | brief, ia | `tokens.md`, `components.md`, `voice.md` | brand feels right on one sample screen |
| `_data-model` | set the data once | brief, ia | `entities.md`, `schema.md`, `api-contracts.md`, `roles.md` | schema covers every flow |
| `features/*` | build each feature | its spec + factory | code → `product/` | run it; accept it |
| `03_integration` | wire slices together | built features | nav, guards, live updates | click through the whole app |
| `04_launch` | ship it | the running app | `env.md`, deploy | site reachable, QA walk clean |

Factory (stable, every feature reads it): `_design-system/`, `_data-model/`.
Product (grows as you build): `features/*/` output and `product/`.

## Build order

Do features in `features/` numeric order — usually **auth/data first** (everything depends on it), core value features next, admin/reporting last, integration and launch after all slices are `verified`.

## Status is whatever exists

A feature's status lives in its `spec.md` frontmatter:
`planned` → `specced` (spec written) → `built` (code in `product/`) → `verified` (a human ran it and accepted).
The site is done when every in-scope feature is `verified` and `04_launch/` passes. **Never** generate all features before the first one is `verified`.

## Work here (the contract)
- **Load:** this file, then the kit's own `SKILL.md` or `START-HERE.md`, which says when each file here is read. If the task is in a subfolder (`feature-slice/`, `intake/`), read that folder's guide next and stop reading here.
- **Skip:** `../example-intake/`, `../example-site/`; anything this guide doesn't name.
- **Process:**
    1. Change the kit here (the source), keeping stand-in names only.
    2. Rebuild the plugin: `kbos connect claude-code --plugin`.
    3. Run the kit's own example once.
- **Outputs:** one changed kit file; run outputs never go here (copy the kit out first).
- **Human check:** The owner runs the kit's example and stops at each review point it names.
