---
id: M44
title: Simplicity ladder, debt ledger, design gate
status: review
updated: 2026-10-30
---
# M44 — Simplicity and design

## Goal
Less code, written down shortcuts, and UI that passes basic design rules (Ponytail, UI UX Pro Max).

## What changed
- **The coder's ladder** (`factory/config/agents/coder.yaml`): does it need to exist → existing code or config →
  standard library → an existing dependency → the smallest edit → new code last. Never remove validation, error
  handling, auth or security to make code smaller.
- **Debt ledger:** tool `record_debt`, table `debt` (migration 0026), `kbos debt list|resolve|add`.
- **Design gate** (`runtime/designcheck.py`): UI files an agent writes go through it inside the compiler gate: alt text,
  clickable divs, icon-only buttons, removed focus, text under 11px. `kbos design check <path> [--advice]` by hand.
  Specialist `design-reviewer` holds the rules a regex can't check.

## Done when
- [x] The gate blocks the five rules and passes good UI; advice never blocks.
- [x] Debt is recorded, listed and paid back; tests `test_build_workflow.py`.
