---
id: M16
title: Public-ready ICM structure
status: building
updated: 2026-10-25
---
# M16 — Public-ready ICM structure

## Goal
A stranger (human or LLM) can clone KBOS, understand any folder from its `CONTEXT.md`, set it up in minutes, and
connect it to the AI tool they already use. Nothing private ships, and nothing the owner uses stops working.

## Deliverables
- six top folders: `app/`, `factory/`, `quality/`, `ops/`, `history/`, `docs/`; every multi-file folder has a `CONTEXT.md`
- all on-disk locations in `app/src/kbos/paths.py`; third-party and personal material in gitignored `references-private/`
- `docs/START-HERE.md`, `docs/setup.md`, `docs/connect/`, README for visitors, MIT `LICENSE`, `CONTRIBUTING.md`
- guided `kbos install`, `kbos doctor`, OpenAI-compatible `/v1/chat/completions`
- `ops/scripts/check_icm.py` (+ unit test + CI), `ops/scripts/smoke.py`, `ops/scripts/publish.py`

## Acceptance test
`ops/scripts/smoke.py --compare baseline` shows no differences; `check_icm.py` passes; in the published copy a
fresh venv + `pip install -e .` + pytest passes and the personal-data scan finds nothing.

## Human check
Owner reads the published copy, pushes it to GitHub, and sets `status: done`.
