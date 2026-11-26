# The Five Website Forms

One skeleton, five jobs — each a specialization of a generic ICM form pointed at building websites. Every form obeys the ten invariants; what changes is what the repeating unit is and what the structure optimizes for.

Contents: Selection · 1 Site Pipeline · 2 Feature Umbrella · 3 Page Library · 4 Content Bundle · 5 Site Map · Composing forms.

## Selection

Ask two questions. First, **what kind of site is this?** Second, **what is the repeating unit of the build?**

| The site is… | Repeating unit | Form |
|---|---|---|
| One site built through a sequence, small feature set | a build stage | **Site Pipeline** |
| A real app: auth, several features, roles, data | a feature slice | **Feature Umbrella** |
| Many pages that share a template, differ in content | a page | **Page Library** |
| Docs / help / structured marketing content | a content node | **Content Bundle** |
| An existing/complex site to map or audit | a node (page/data/role) | **Site Map** |

When unsure between Site Pipeline and Feature Umbrella: if you can name three or more independent features that each have their own screens, data, and rules, it's a Feature Umbrella. If it's basically one flow, it's a Site Pipeline.

---

## 1. Site Pipeline — the build line for one site

The default shape. One site gets built through a repeatable sequence, a human reviews at each boundary, and a working site leaves at the end. Best for a focused site with a small, non-branching feature set (a landing page, a booking form, a small tool).

```
{site}/
├─ CLAUDE.md               identity + routing table
├─ CONTEXT.md              the build pipeline in one screen + status rules
├─ 00_brief/               brief.md — who/what/why, success criteria, constraints
├─ 01_ia/                  sitemap.md · flows.md   (routes + primary flows)
├─ _design-system/         FACTORY: brand.md · tokens.md · components.md · voice.md
├─ 02_build/               CONTEXT.md — build the pages/flow from the factory
├─ 03_launch/              CONTEXT.md — env, QA walk, deploy, definition of done
├─ product/                the app code (or POINTER.md → repo)
└─ setup/questionnaire.md  configure the factory once
```

**Defining moves:**
- Handoff = one stage's output is the next stage's input. The sitemap feeds the build; the built site feeds the launch check. A human edits the file in between.
- Each contract carries a "load this / do NOT load that" inputs table pointing at the factory.
- `status` is answered by scanning which stages have output and whether `product/` runs.
- The cheapest correction is at the earliest gate: fix the sitemap before building, fix a component before wiring the whole page.

**Watch for:** a Site Pipeline straining under a real app's worth of features (promote to Feature Umbrella — give each feature its own slice); building before the brief is settled (the brief is the north star — settle it first).

---

## 2. Feature Umbrella — a portfolio of feature slices (the app shape)

**This is the DineFlow shape** and the workhorse for real web apps. Many feature slices — auth, orders, reservations, dashboard, users, payments — each a self-contained mini-pipeline, all sharing **one** design-system and **one** data-model factory. The root is a map, not a single sequence.

```
{app}/
├─ CLAUDE.md               the map: what the app is, which slice for which job
├─ CONTEXT.md              build order + status across all slices
├─ 00_brief/               brief.md
├─ 01_ia/                  sitemap.md · roles.md · flows.md
├─ _design-system/         SHARED FACTORY: brand · tokens · components · voice
├─ _data-model/            SHARED FACTORY: entities · schema · api-contracts · roles
├─ features/
│  ├─ 01-auth/             CONTEXT.md · spec.md   (login, roles, guards)
│  ├─ 02-orders/           CONTEXT.md · spec.md
│  ├─ 03-reservations/     CONTEXT.md · spec.md
│  ├─ 04-dashboard/        CONTEXT.md · spec.md
│  └─ 05-users/            CONTEXT.md · spec.md
├─ 03_integration/         CONTEXT.md — nav, guards, real-time, payments across slices
├─ 04_launch/              CONTEXT.md — env/secrets, QA, deploy, done
├─ _templates/feature-slice/   the stamp for a new feature
└─ product/                the app code
```

**Defining moves:**
- **A new feature is a copy of `_templates/feature-slice/`, not a blank folder.** The template is the schema for what a feature spec must contain.
- Each slice is self-contained: it reads the factory and its own spec, and produces its own code. Slices "don't share state" except through `_design-system/` and `_data-model/`.
- The root map routes by task ("building login → 01-auth; the admin view → 04-dashboard") and holds nothing else.
- **Build one slice, run it, approve it, then the next.** Never generate all features before any has been reviewed running. Expect a U-curve of human editing: heavy on auth + data model (they anchor everything), lighter in the middle, heavy again at integration and launch.
- Every slice's spec carries frontmatter (`status: planned|specced|built|verified`, `role:`, `route:`) so build status is a scan, not a meeting.

**Watch for:** a color or a `User` shape redefined inside two slices (pull it up into the factory, link down); the root map going stale as features evolve (the map states only what rarely changes — the current feature list and which slice owns what); a slice that quietly does two features (split it).

---

## 3. Page Library — the unit is a page

Nothing "runs" to a single deliverable; pages (landing variants, blog posts, product pages, portfolio entries) get created from a shared template and accumulate. The structure optimizes uniform shape and easy addition. Best for marketing sites, blogs, portfolios, directories.

```
{site}/
├─ CLAUDE.md               the map (identity + routing)
├─ 00_brief/               brief.md
├─ _index/                 log.md — one line per page: slug + status + route
├─ _design-system/         FACTORY: brand · tokens · components · voice
├─ _templates/
│  └─ page-spec.md         the stamp: every page starts as a copy
├─ pages/
│  ├─ home.md              each page the same internal shape (spec + content)
│  ├─ pricing.md
│  └─ blog/first-post.md
└─ product/                the built site
```

**Defining moves:**
- **A new page is a copy of the page template, not a blank file.** The template *is* the page schema (hero, sections, SEO frontmatter, CTA).
- The index log is the source of truth for what pages exist, their route, and status (`draft → written → built → live`).
- Content and layout are separate: the template defines layout (from the factory); each page file carries only its content + which sections it uses.
- Pages can recurse: a page may internally be a mini pipeline (a landing page whose sections are individually specced) — but uniformity across pages is what makes the library maintainable.

**Watch for:** pages drifting from the template shape (re-stamp them); the index log absorbing page content (it's a catalog line, not the page); bespoke one-off pages that ignore the design system (bring them back to the tokens or record the exception explicitly).

---

## 4. Content Bundle — the product is navigable content

The deliverable is a body of navigable content: documentation, a help center, a knowledge base, structured marketing/story content. Often the site *is* the content, and the code is a thin renderer. Best for docs sites, help centers, content-heavy marketing.

```
{site}/
├─ CLAUDE.md
├─ 00_brief/               brief.md — audience, voice, what "helpful" means
├─ _design-system/         FACTORY: tokens · components · voice (voice matters most here)
├─ content/                the product:
│  ├─ index.md             the map: what's here, section by section
│  ├─ getting-started/     always-load essentials
│  ├─ guides/             load-by-task
│  └─ reference/          deep detail, loaded last
├─ _index/                 nav.md — the built navigation tree (generated)
└─ product/                the renderer/site
```

**Defining moves:**
- Every content node carries typed frontmatter (`type:`, `audience:`, `status:`, `updated:`) — labels make it queryable, links make it a graph.
- Nodes cross-link by relative path; navigation is link-following, not folder-crawling. A link that doesn't resolve yet marks a page worth writing, not an error.
- `voice.md` is the load-bearing factory file — consistency of tone across hundreds of pages is the whole product.
- Layered reading: essentials first, task guides second, reference last. Never slurp the whole bundle to answer one question.

**Watch for:** the bundle organized by internal team structure instead of by what a reader needs (organize by the reader's questions); frontmatter fields nobody queries (cut them); content edited in the built site instead of in the source files (fix the source, regenerate).

---

## 5. Site Map — an existing/complex site as a graph

The subject is a whole site or app, mapped as nodes + links: pages, routes, data assets, roles, and integrations, with the edges between them. Best for **auditing or planning** a complex or existing app before building or restructuring — the analysis layer, not the build layer.

```
{site}/
├─ CLAUDE.md / AGENTS.md   entry (one generated from the other)
├─ FILE-MAP.md             GENERATED index — agents jump here, never crawl
├─ _meta/schema.md         the closed set of node types + labels
├─ pages/
│  └─ checkout.md          page node: route · role-gated? · data it reads/writes
├─ data/
│  └─ data-orders.md       data asset: shape, source of truth, sensitivity
├─ roles/                  who can see/do what
├─ integrations/           stripe.md · auth.md · email.md — external edges
└─ dashboards/00-tracker.md   live queries over frontmatter (what's built, what's risky)
```

**Defining moves:**
- A closed set of node types (page, flow, data-asset, role, integration) defined once in `_meta/schema.md`; every node declares its `type:`.
- Page nodes carry `route:`, `role:` (who may see it), and `reads:`/`writes:` as wikilinks to data assets — the links draw the site graph on their own.
- The map is a *data event*: built by walking the real app with the owner; every session ends in clean node files, not notes.
- High-traffic + high-complexity + sensitive-data pages surface as the priority/risk candidates.

**Watch for:** the schema mandating node names the files stopped using (reconcile immediately); mapping becoming an end in itself (the map exists to drive a build or restructure — hand off to a Feature Umbrella once the picture is clear); node types multiplying past what anyone queries.

---

## Composing forms

The forms nest, because the invariants are recursive:

- A **Feature Umbrella** whose `products` feature is internally a **Record library** (each product a uniform record) and whose `blog` feature is a **Page Library**.
- A **Site Pipeline** whose marketing section is a **Page Library** and whose docs section is a **Content Bundle**.
- A **Site Map** used to *audit* an existing app, then handed to a **Feature Umbrella** to *rebuild* it slice by slice.
- An **Umbrella** over several sites (a multi-brand company) that all draw on one shared `_design-system/` as their factory.

One rule stays absolute when composing: each level has its own small catalog (`CLAUDE.md` / `CONTEXT.md`), and no level's catalog describes the internals of the level below — it links down and stops.
