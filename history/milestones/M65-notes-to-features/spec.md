---
id: M65
title: From the owner's notes — access that ends, the launch check, the privacy statement and erasing a person
status: review
updated: 2026-11-01
---
# M65 — From the owner's notes

## Goal
The owner's voice notes (business protection, security checklists, AI-code and consultant risks) asked for things
KBOS didn't do yet. The notes themselves went into the owner's own knowledge (project "Business protection"), not
the repo. Faster voice was planned and then skipped: after M65 KBOS is in a feature freeze (selling first).

## Deliverables
- **Access that ends:**
  - migration `0040_grants.sql` and `runtime/grants.py`: one written job, a time limit or a run, and the access
    ends by itself;
  - `ToolRegistry.computer_ok` and `check(…, run_id)` use the effective level;
  - `ConnectorCfg.needs_grant` hides a connector until it's granted;
  - runs that finish or are canceled end their grants;
  - surfaces: `kbos grant`, `/api/grants`, the Grants panel, MCP `grants` (read-only), and a doctor warning when
    standing access is above read.
- **The launch check:** `factory/config/security/launch-checklist.yaml` (49 items) and `security/launch.py`:
  - signs in the code;
  - the privacy policy against what the code collects;
  - a delete path;
  - the platforms you depend on;
  - the static audit;
  - the fix prompts.

  Surfaces: `kbos launch check | prompts`. Eval `launch-check-finds-gaps`.
- **Privacy:**
  - `privacy.statement` (`kbos privacy report`, `/api/privacy/statement`);
  - `privacy_erase.py`: preview, then erase with the preview's token, then a receipt without the name, with
    documents deleted only when you pick them;
  - `kbos privacy erase`, `/api/privacy/erase`, `DELETE /api/conversations/{id}`. No MCP tool erases.

## Acceptance test
`test_grants.py` (5), `test_launch_check.py` (3), `test_privacy_erase.py` (4), the eval, and the full suite.
