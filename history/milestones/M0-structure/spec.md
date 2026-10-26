---
id: M0
title: ICM structure
status: review
updated: 2026-10-24
---
# M0 — ICM structure

## Goal
Move references out of _archive, scaffold every folder with its CONTEXT.md, root router, ADRs, playbooks, templates, git init.

## Deliverables
- references/ shelf with INDEX
- CLAUDE.md <50 lines, CONTEXT.md router
- docs/ + ADR 0001-0003
- playbooks/ + /icm-architect command
- _templates/

## Acceptance test
A cold agent reaches any subsystem from CLAUDE.md in <=3 reads.

## Human check
Owner runs the acceptance test (or reads its output) and sets `status: done`.
