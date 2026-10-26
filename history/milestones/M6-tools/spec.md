---
id: M6
title: Tools, sandbox, artifacts
status: review
updated: 2026-10-24
---
# M6 — Tools, sandbox, artifacts

## Goal
Calendar (local + ICS + Google), web search backends, sandbox container, html_artifact, Google Docs export, custom personas UI.

## Deliverables
- tools/ calendar, sandbox, html_artifact, gdocs
- sandbox/ container
- config/agents custom personas

## Acceptance test
Calendar create is idempotent; sandbox has no network; artifacts are single-file HTML.

## Human check
Owner runs the acceptance test (or reads its output) and sets `status: done`.
