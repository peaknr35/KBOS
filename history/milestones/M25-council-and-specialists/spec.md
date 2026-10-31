---
id: M25
title: Council, specialists and provider fallback for the workers
status: review
updated: 2026-10-28
---
# M25 — Council, specialists and provider fallback

## Goal
Give KBOS's workers three new abilities, taken as concepts from two open-source projects (nothing copied):
- a **council**, where advisors argue a decision and the Chair scores the verdict;
- a **specialist catalog** of expert lenses any worker can take on;
- **provider fallback**, so a provider that's out of quota or missing a model doesn't fail the work.

## Deliverables
- **Provider fallback** (`providers/health.py`).
  - Classifies each error: quota, missing model, unreachable, auth or transient.
  - Puts a failing provider on cooldown, until its stated reset when one is given.
  - `[models] fallback` sets the order (`auto` = the default first, then every other configured provider).
  - A task moves to the next healthy provider without spending an attempt. Chat falls back before its first token,
    unless you picked the provider yourself.
  - The Workers screen shows a fallback badge and has **Retry all failed** (`POST /api/tasks/retry-failed`).
- **Specialists** (`runtime/specialists.py`).
  - Six ship in `factory/config/specialists/`. `kbos agents import <folder>` adds any agency-style library to
    `data/specialists/` (private).
  - Roles are mapped by division. `kbos agents list|star|unstar|set --role` curate them; the Agents screen has a
    catalog with search and stars.
  - The director sees the starred specialists plus the best matches for each goal, and names one per crew line:
    `[role @slug]`. `kbos dispatch --specialist` and MCP `dispatch(specialist=)` give a whole run that lens.
  - The lens comes before KBOS's own rules, so the rules win. A run's persona now applies to every role it fits.
- **Council** (`runtime/council.py`).
  - Eight role seats ship in `factory/config/council/seats/`, including the money guard and a devil's advocate.
    Private named lenses (`kbos council lens add`) are labelled as simulations, and their quotes are checked against
    their own imported sources.
  - The roster and board mode (`ask|auto|default`) live in `data/council/roster.json`.
  - One durable `council` task runs brief → board → round 1 → cruxes → round 2 → draft → round 3 → verdict, with a
    checkpoint after each step.
  - `score()` is pure Python: bands, the ruin cap, the one-way-door cap, the unanimity check, spread, confidence and a
    pillar scorecard. The verdict is written as markdown and saved as a decision record.
  - Ways in: `kbos council "<decision>" [--quick] [--seats] [--all]`, `kbos council ask|board|lens`, MCP `council` /
    `council_ask`, `/api/council`, and the dashboard **Council** screen (print-to-PDF, `.md` download).
- **Eval cases:** council-ruin-cap, council-unanimity-crux, council-quote-verified, council-decision-record.

## Acceptance test
- `test_provider_fallback.py`, `test_specialists.py` and `test_council.py` pass.
- `kbos eval run --provider stub --strict` passes.
- `npm run build` succeeds.
