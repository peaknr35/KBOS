---
id: M43
title: Security crew — a static audit of any folder and a safe probe of your own KBOS
status: review
updated: 2026-10-30
---
# M43 — Security crew

## Goal
Catch security holes before anyone else does (Trail of Bits' audit skills, Strix's "attack it and prove it"), without
ever touching anything that isn't yours.

## What changed
- **`security/audit.py`, `kbos secure audit <folder>`:** rules as data (`factory/config/security/rules.yaml`):
  hard-coded keys, eval/exec, shell=True, pickle, unsafe yaml, SQL built from values, TLS checks off, raw HTML,
  paths from request input, weak hashes for secrets, open CORS, debug on. Secrets are masked everywhere.
  - `--variants <id>`: every line with the same call shape. `--triage`: the local model judges each finding.
  - `kbos: allow <rule>` marks a reviewed exception.
- **`security/probe.py`, `kbos secure probe`:** only 127.0.0.1 / localhost / ::1. Static: every route must depend on
  `caller` or `board_person`. Live, GET only: protected routes must refuse a request without the token; plus path
  traversal, CORS and security headers. Never a POST, never a response body printed.
- Reports in `data/runs/sec_<id>/`; `kbos doctor` shows the last one; MCP `security_audit`; specialist
  `security-auditor`. The dashboard now sends nosniff, frame and referrer headers.

## Done when
- [x] On KBOS itself: 0 high findings; all 184 routes need a login; 92 protected GETs refused without the token.
- [x] Tests `test_security.py`; eval `secure-finds-planted-problems`.
