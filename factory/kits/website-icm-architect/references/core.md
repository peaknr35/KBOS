# ICM Core — for website workspaces

The canon, distilled from the ICM paper (arXiv:2603.16021) and applied to building websites. Read this when writing contracts, arguing a structural call, or checking a website workspace against the method.

Contents: Five principles · Five-layer hierarchy · The stage/feature contract · Naming · Library rules · Token discipline · Where ICM stops.

## The five design principles (in website terms)

1. **One stage, one job** (Unix / Parnas). A build stage does one thing and writes to its own folder. `01_ia` maps the site; it does not also design components. A feature slice builds *one* feature end to end; it does not reach into another slice's code. A stage that defines the schema does not also style the buttons.
2. **Plain text as the interface** (Kernighan & Pike). Stages and slices hand off through markdown and code files, not through anyone's memory of a chat. The sitemap, the schema, each feature spec, the design tokens — all plain files a human can open and edit. No decision lives only in a conversation.
3. **Layered context loading.** An agent building the "orders" feature loads: the orders spec, the design system, and the `Order`/`User` entities — not the auth code, not the marketing copy, not the whole repo. Prevention, not compression: never load the tokens rather than summarize them later.
4. **Every output is an edit surface** (Horvitz / Shneiderman). The sitemap, the schema, and each feature spec are editable *before* the expensive code exists. A human corrects the plan cheaply, then the code is generated to match. This is where the speed comes from.
5. **Configure the factory, not the product** (continuous delivery). Brand, tokens, components, schema, roles, and voice are set up **once** in `_design-system/` and `_data-model/`. Every feature is built from that one configuration. Change a token once, and every feature that reads it inherits the change.

Stated once: *build sequencing is the folder numbering; context scoping is the folder hierarchy; build state is the files on disk; coordination is one feature's spec/output being the next step's input.* The filesystem does what a build framework would do in code.

## The five-layer context hierarchy

| Layer | Typical file | Question it answers | Role | Size |
|---|---|---|---|---|
| L0 | `CLAUDE.md` | What is this site? Where do I go? | routing | 300–800 tokens |
| L1 | root `CONTEXT.md` | What's the build order, what's the status? | routing | 200–500 tokens |
| L2 | stage / feature `CONTEXT.md` | What do I build here, from what? | **the control point** | 200–500 tokens |
| L3 | `_design-system/`, `_data-model/` | What tokens, schema, and rules apply? | factory (stable) | 500–2k tokens |
| L4 | `features/*/output`, `product/` | What code am I writing / did I write? | product (per-feature) | varies |

- L0–L2 are the catalog: small, stable, no design or code payload.
- **L2 is the control surface of the whole build.** A feature contract's Inputs section is what makes context selection explicit — it says load *these* factory files and *these* entities, and no more. That is the difference between a focused 4k-token build and a 40k-token mega-prompt.
- L3 vs L4 is the factory/product split. L3 = the recipe (`tokens.md`, `schema.md`, `voice.md`). L4 = the built rooms (the actual React/Express/Prisma code).
- Large factory folders get their own internal `CONTEXT.md` router — the L1 pattern applied recursively. A `_design-system/` with 30 components gets a `components/CONTEXT.md` index.

## The stage / feature contract format

Every build stage and every feature slice carries a `CONTEXT.md` shaped like this (copy from [../assets/templates/stage-CONTEXT.md](../assets/templates/stage-CONTEXT.md)):

```markdown
# features/02-orders — build the ordering feature

One job: let a customer build a cart and place an order, and let staff see it.

## Inputs
- Working (this feature): spec.md
- Reference (factory): ../../_design-system/components.md, ../../_design-system/tokens.md
- Reference (factory): ../../_data-model/entities.md  (Order, OrderItem, MenuItem)
- Reference (factory): ../../_data-model/api-contracts.md  (POST /orders, GET /orders)

Do NOT load: other feature slices, the marketing copy, the whole schema — only Order/OrderItem/MenuItem/User.

## Process
1. Read spec.md for the flow and acceptance criteria.
2. Build the API routes per api-contracts.md, using the Order entities only.
3. Build the UI from components.md + tokens.md — no new colors, no ad-hoc buttons.
4. Wire cart state; place order; reflect status.

## Outputs
- Code → product/ (routes/order.*, components/order/*, order store)
- Update spec.md frontmatter: status: built

## Human check
Run the app. Add two items to a cart, place the order, confirm it appears in the staff view with the right total. Edit the spec and rebuild if the flow is wrong — cheaper now than after integration.
```

Rules: inputs are exact paths, split working (this feature) vs reference (factory). Name the *specific entities* a feature touches, not "the schema." The process is numbered and short — design rules live in `_design-system/`, not restated here. Exactly one human check, and it is *something a person does in the running site*, not a vague "review."

## Naming conventions

- Build stages: `NN_kebab-name` (`00_brief`, `01_ia`, `03_integration`, `04_launch`).
- Feature slices: `NN-kebab-name` inside `features/` (`01-auth`, `02-orders`, `03-dashboard`). The number is build/priority order; renaming reprioritizes.
- Pages (Page Library): `kebab-slug.md` or Title Case where a human browses them — pick one and record it in the schema.
- Factory / system folders get an underscore prefix and sort to the top: `_design-system/`, `_data-model/`, `_templates/`, `_archive/`, `_index/`. Underscore = "about the build, not a feature of it."
- Data assets in the model: `data-<thing>.md` or the entity name; API contracts grouped in `api-contracts.md`.
- Entry file: `CLAUDE.md` for Claude Code, `AGENTS.md` for other agents. If both exist, one is generated from the other or is a one-line pointer — never two hand-maintained copies.
- Templates are blank, named for what they produce, and live together in `_templates/`.
- **The schema is law.** If `_data-model/entities.md` says the entity is `MenuItem`, the code says `MenuItem`. When the schema doc and the code disagree, reconcile the same day — drift between the model and the code is the most common decay in a website ICM.

## Library rules

- **The catalog holds no code.** `CLAUDE.md` and `CONTEXT.md` route; they never contain component code, tokens, or schema. When a routing file grows, it is absorbing payload — move it to the factory or a slice, leave a pointer.
- **One home per fact; a link beats a copy.** The brand color is defined once in `tokens.md`. The `User` shape is defined once in `entities.md`. A feature that needs them links; it does not restate them. Duplication is how a design system rots into inconsistency.
- **Generated indexes are never hand-edited.** A `FILE-MAP.md` or build tracker built from frontmatter by a script cannot drift; a hand-curated one always does.
- **The structure is the documentation.** A new collaborator (or a fresh agent) understands the whole site by reading `CLAUDE.md`, then `CONTEXT.md`, then the feature contracts top to bottom — without running anything and without asking anyone.
- **Method and instance live apart.** The blank `_templates/feature-slice/` is a different artifact from any built feature. Extract the template before it tangles with real specs.
- **Every work session ends in an artifact.** A planning call, a design review, or a feature discussion that produces only vibes has failed the structure. It ends with an edited spec, updated tokens, or a new slice — a file the structure can hold.

## Token discipline

A build step's full context — `CLAUDE.md` + the feature contract + the factory files it names + its spec — should land around **2,000–8,000 tokens**. That keeps the model in its best-performing range and keeps every build auditable. A monolithic "here's the whole app, now add orders" prompt runs 30k–50k tokens, most of it irrelevant to orders. ICM never loads those tokens. If a feature's context balloons: split the feature, tighten the Inputs to the exact entities it touches, or push detail into a factory file the contract points at but doesn't inline.

## Where ICM stops (for websites)

Name these honestly:

- ICM structures the **build** — plan, factory, specs, generated code, and the human-review loop. It is not the app's runtime, not its CI/CD, not its hosting.
- **Real-time multi-user serving, deployment, and scaling** are real code and real infra. The workspace *plans and checklists* them (`04_launch/`), it does not replace them.
- **Automated mid-build branching** — a human choosing "build feature 3a not 3b" is natural; the *system* auto-branching on generated output pushes ICM back toward being the framework it replaced.

The claim is not that ICM builds websites without code. The claim is that for the sequential, human-reviewed, repeatable work of *taking an idea to a built site* — most of the effort — the folder-as-architecture is faster, clearer, and far cheaper in tokens than re-explaining the whole site every session.
