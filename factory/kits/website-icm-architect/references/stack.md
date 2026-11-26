# Website Build Reference — stack, slices, and the quality bar

Read when writing `_design-system/` / `_data-model/`, choosing a stack, or writing the launch checklist. This is the layer that makes a website ICM produce a *real* site, not a plan-shaped pile of markdown.

Contents: Choosing a stack · Anatomy of a feature slice · The production-ready quality bar · The factory files · Env & secrets discipline · Definition of done.

## Choosing a stack — decide once, record once

Pick the stack at foundations time and write it into `_design-system/stack.md` (or the top of `_data-model/`). Every feature builds to it; no slice re-litigates it. Choose by matching the site's real needs, not by novelty.

| The site is… | Sensible default stack |
|---|---|
| Static landing / marketing / portfolio | Astro or Next.js (static export) + Tailwind; deploy to Vercel/Netlify/Cloudflare Pages |
| Content / docs / help center | Astro or Docusaurus, or Next.js + MDX; content in the repo |
| Full web app / SaaS / dashboard | React + React Router (or Next.js) + Tailwind + a component lib (shadcn/ui) frontend; Node/Express (or Next API routes) backend; Postgres or MongoDB via Prisma; an auth library (Better Auth / Auth.js); TypeScript full-stack |
| E-commerce / booking / POS | The app stack above + Stripe + real-time (Socket.io / server events) + background jobs (Inngest/queues) |

This is the DineFlow stack, and it is a proven, current default for a real app: **React · React Router · TanStack Query · Tailwind · shadcn/ui · Recharts · Node/Express · Prisma · MongoDB · Better Auth · Stripe · Gemini/Claude for AI · Inngest for jobs · Socket.io for real-time · TypeScript throughout.** Use the latest Claude models (Opus 4.8, Sonnet 5, Haiku 4.5) when the site has AI features.

Record the decision, and *why*, in [templates/decision-log.md](../assets/templates/decision-log.md) so no future session re-opens it.

## Anatomy of a feature slice

A feature slice is a **vertical cut** through the whole stack for one capability — this is why the DineFlow repo has parallel `routes/order.ts`, `controllers/order.ts`, `components/order/*`, and `Order` models. In a website ICM, the slice's `spec.md` names all of it, and its `CONTEXT.md` points at exactly the factory pieces it needs. A complete slice covers:

1. **The flow** — what the user does, screen by screen, with acceptance criteria ("customer adds ≥1 item, sees a running total, places order, gets confirmation").
2. **Data** — which entities it reads/writes (named exactly, from `_data-model/entities.md`), and any new fields it needs (add them to the model, don't invent them in the slice).
3. **API** — the endpoints, from `_data-model/api-contracts.md` (`POST /orders`, `GET /orders?status=`). Method, path, auth/role required, request and response shape.
4. **UI** — the screens/components, built only from `_design-system/components.md` + `tokens.md`. No new colors, no ad-hoc buttons — extend the design system if something's missing, then use it.
5. **Permissions** — which roles can do what (from `_data-model/roles.md`). Guard both the API and the UI.
6. **States** — loading, empty, error, success. A slice isn't done until these exist.
7. **The human check** — the one thing a person does in the running app to accept the feature.

Build a slice in this order, and stop at the human check before the next slice. Correcting the spec is minutes; correcting a built-and-integrated feature is hours.

## The production-ready quality bar

"Built" means it runs and a person accepted it. "Production-ready" — the bar the DineFlow demo sets, and what most real apps need — means:

- **Auth & roles** — real login, sessions, and role-based permission on every protected route and view (DineFlow: Admin / Manager / Staff / Kitchen / Customer). Guard the API, not just the UI.
- **A real data model** — a defined schema (Prisma/SQL), migrations, relations, and validation. Not mock arrays.
- **Real states everywhere** — loading, empty, error, and success for every data view. Optimistic updates where it helps.
- **Payments** (if commerce) — a real provider (Stripe), webhooks, and idempotency. Never hand-roll payment state.
- **Background jobs** (if slow work) — email, AI generation, exports run off the request path (Inngest/queue), observable in a dev dashboard.
- **Real-time** (if collaborative/live) — Socket.io or server-sent events for order boards, dashboards, notifications.
- **An admin surface** — a dashboard with the metrics and controls the operator actually needs (DineFlow: AI briefings, charts, activity log, user management).
- **Responsive & accessible** — works on mobile; semantic HTML; keyboard-navigable; sufficient contrast (the design tokens should encode this).
- **Env & secrets handled** — see below.
- **Deployable** — a documented path to a real host, not just `localhost`.

Not every site needs all of this. A landing page needs none of the backend rows. Match the bar to the brief — but name in `00_brief/` which of these the site *does* need, so "done" is unambiguous.

## The factory files

Write these once. Every feature reads them; no feature redefines them.

**`_design-system/`**
- `brand.md` — name, one-line positioning, personality, logo/imagery direction.
- `tokens.md` — color palette (with roles: bg, surface, text, primary, danger…), type scale, spacing scale, radii, shadows, breakpoints, dark-mode values. These map straight to Tailwind config / CSS variables. **This is the single home for every color and size.**
- `components.md` — the component inventory: buttons, inputs, cards, tables, modals, nav, toasts — each with its variants and states. Features pick from here; if something's missing, add it here first.
- `voice.md` — copy tone, microcopy rules, how errors and empty states speak.

**`_data-model/`**
- `entities.md` — every entity, its fields and types, and its relations, in prose or a table. One home for the shape of each noun.
- `schema.md` (or `schema.prisma`) — the actual schema the code uses. Keep it in lockstep with `entities.md` — reconcile drift the same day.
- `api-contracts.md` — every endpoint: method, path, role required, request/response shape.
- `roles.md` — the roles and a permission matrix (role × action).

## Env & secrets discipline

- Every external service (DB, auth, payments, email, storage, AI, push) has env vars. List them once in `04_launch/env.md` with **where to get each key** (the DineFlow README is the model: numbered "go here → create → copy" steps per service).
- Ship a committed `.env.example` with every key present and blank; the real `.env` is gitignored. Never write real secrets into any workspace file, spec, or markdown — the workspace is plain text a human and an agent both read.
- The agent building a feature reads *which* env vars exist and their purpose; it never needs the values. Values are the user's to place, following prohibited-action rules (credentials are entered by the user, not the agent).

## Definition of done

A website ICM is "done" for a given feature when its slice frontmatter reads `status: verified` — meaning the code exists in `product/`, it runs, and a human performed the slice's human check and accepted it. The *site* is done when every feature in the current `00_brief/` scope is `verified`, the `04_launch/` checklist passes (env set, QA walk clean, deploy target reachable), and the walk test passes. Everything beyond that scope is a new brief, not scope creep in this one.
