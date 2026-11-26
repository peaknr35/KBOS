---
id: M12
title: Crew + action tools (from an earlier prototype)
status: review
updated: 2026-10-25
---
# M12 — Crew + action tools

## Goal
The director plans a small crew (≤ 4 researcher / coder / analyst workers with dependencies) that runs in parallel;
the writer edits it into one report; each role can use its own model; every finished run leaves a lesson; `handoff`
carries the day into tomorrow's brief. Workers can call HTTP APIs, use spreadsheets and SQLite, and plugins
(GitHub, HubSpot, Shopify, Gmail drafts) — anything that changes the outside world waits for your approval.

## Deliverables
- spec `## Crew` section (render/parse/coerce + contract), `plan_tasks` DAG, `run_coder` / `run_analyst`, teammates'
  evidence as the dependent worker's starting evidence, `[roles.<role>]` provider/model (the turn loop now passes it)
- lessons on run end (`_lesson`, trust medium); `kbos handoff`; briefing shows handoff, new insights, claims to review
- `tools/actions.py` (http_request, sheet_read/write, sqlite_query), per-call approval (`approval_if`)
- `tools/plugins.py` + `plugins/{github,hubspot,shopify,gmail}`; `kbos plugins`; `/api/plugins`, `/api/crew`
- personas `coder.yaml`, `analyst.yaml`; researchers get `http_request` + `plugins`

## Acceptance test
`pytest tests/unit/runtime/test_actions.py`
