---
id: M53
title: The architecture, drawn and justified
status: review
updated: 2026-10-30
---
# M53 — Architecture map

## What changed
`cli/architecture.py` (`kbos architecture`, `--check`) writes `docs/architecture/map.md`: a Mermaid diagram of the
packages and their imports, and per part the ADRs, milestone specs and `Why:` lines that explain it. `check_icm.py`
warns on parts with no written reason.

## Done when
- [x] Every package listed with its reason; the one without (the context compiler) flagged for its owner (`test_architecture.py`).
