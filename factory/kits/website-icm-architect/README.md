# Website ICM Architect

A Claude skill that turns a **rough description of a website, web app, product, or business** into a walkable **ICM website workspace** — a folder-and-markdown build architecture that one AI agent walks to build the whole site — or audits an existing repo and restructures it into that shape.

It's [ICM](https://github.com/RinDig/Interpreted-Context-Methdology) (Interpretable Context Methodology) pointed at one job: **building websites 100× faster** by making the plan, the factory, and the product all walkable structure instead of a 40k-token mega-prompt re-explained every session.

## What it produces

A workspace with three parts an agent loads a slice of at a time:

- **Brief** (`00_brief/`) — what to build and why; the north star.
- **Factory** (`_design-system/`, `_data-model/`) — brand, tokens, components, voice, entities, schema, API contracts, roles. Written **once**; every feature builds from it.
- **Product** (`features/*`, `product/`) — one feature slice at a time, each with a contract (`CONTEXT.md`) and a spec, producing real code, reviewed running before the next.

Status ("what's built?") is a scan of feature frontmatter, not a meeting. A fresh agent can open the root, say what the site is, build the next unbuilt feature from its contract + the factory alone, and report status — the **walk test**.

## Three modes

- **Intake mode** — the front door for client work. Drop in the client's own words (a call transcript, notes, an email, brand docs) **and** let it research their existing online presence (current/inactive site, reviews & reputation, socials, local competitors); the skill fuses both into a structured `extraction.md`, auto-detects the business type, asks only the 2–5 gap questions, and scaffolds the right-sized workspace. **No middleman translating** — the client's description + their real online footprint go in, a buildable workspace comes out. The research engine is pluggable (built-in fetch/search, or khoj / an OpenRouter deep-research MCP / deepcloak).
- **Build mode** — you describe it yourself → sized to the smallest good structure, one of five website forms, scaffolded with contracts and a configured factory.
- **Restructure mode** — an existing/inactive/one-page site or repo → inventoried, classified (catalog / contract / factory / product / dead), a migration plan you approve, then overlaid or migrated and validated.

Running many clients? An **agency umbrella** (see `references/agency.md`) holds every client under one private root — you see all of them; no client can see another (structurally, not by a toggle). A **business-type playbook** (`references/business-types.md`) sizes each client — restaurant, hardware store, hospital, church, and more — to the correct form and page/feature set.

## The five website forms

| Form | For |
|---|---|
| **Site Pipeline** | one site built through a sequence; small feature set |
| **Feature Umbrella** | a real app: many feature slices over one factory (the DineFlow shape) |
| **Page Library** | many pages sharing a template (marketing, blog, portfolio) |
| **Content Bundle** | docs / help / structured content |
| **Site Map** | mapping or auditing an existing/complex site as a graph |

## Contents

```
website-icm-architect/
├─ SKILL.md                  the method: invariants, intake/build/restructure modes, walk test
├─ references/
│  ├─ research.md            presence research: current site, reviews, socials, competitors → redesign signal (pluggable engine)
│  ├─ business-types.md      playbook: sizes each business (restaurant, hardware, hospital, church…)
│  ├─ agency.md              many clients, one private root, zero cross-leak
│  ├─ core.md                ICM canon for websites: principles, hierarchy, naming, tokens
│  ├─ forms.md               the five website forms in depth
│  ├─ stack.md               stack choice, feature-slice anatomy, production quality bar, env
│  └─ walk-test.md           the walk test as a runnable checklist
├─ scripts/
│  ├─ status.py              derive build status from page/feature frontmatter
│  └─ filemap.py             generate the routing index
└─ assets/
   ├─ templates/             copyable starters (CLAUDE.md, feature-slice/, intake/, …)
   ├─ example-site/          a complete, walkable mini workspace (a cafe ordering site)
   └─ example-intake/        two worked intakes: church (from transcript) + hardware store (from online-presence research)
```

## Try it

- "Turn *[your idea]* into a website workspace."
- "ICM this repo" (in an existing website folder).
- Or read `assets/example-site/` top to bottom, then run the walk test in `references/walk-test.md` against it.

Method: Interpretable Context Methodology (Van Clief & McDermott, arXiv:2603.16021, MIT-licensed). Built to specialize the general [icm-architect](https://github.com/RinDig/icm-architect) skill toward websites.
