---
id: M1
title: Core, providers, auth, Docker
status: review
updated: 2026-10-24
---
# M1 — Core, providers, auth, Docker

## Goal
Package skeleton, settings loader, SQLite migrations, provider adapters, both auth modes, health endpoints, redacting logs, install flow, Dockerfile + compose.

## Deliverables
- src/kbos/config.py, storage/
- providers/ openai_compat + anthropic + stub
- api/ auth + /healthz /readyz
- kbos install
- deploy/Dockerfile, compose.yaml

## Acceptance test
pytest tests/unit/system/test_providers.py tests/unit/system/test_auth.py pass; docker compose up -> /healthz 200.

## Human check
Owner runs the acceptance test (or reads its output) and sets `status: done`.
