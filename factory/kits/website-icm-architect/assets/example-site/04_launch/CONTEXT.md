# 04_launch — ship it

One job: get the built, verified app onto a reachable URL with real config.

## Inputs
- Working: env.md (this folder)
- Reference: ../00_brief/brief.md (definition of done)
- Reference: all `features/*/spec.md` — every one must read `status: verified` first

## Process
1. Confirm all four features are `verified` (scan the specs).
2. Fill real values into `.env` from `env.md`; keep `.env.example` complete and committed.
3. QA walk: run the primary flow in `01_ia/sitemap.md` end to end on a staging URL.
4. Deploy frontend (Vercel) + backend (Railway/Render) + Postgres; set Stripe webhook to the live URL.

## Outputs
- A reachable production URL, recorded here.

## Human check
Open the production URL as a customer, place a Stripe test order, confirm staff and dashboard reflect it.
