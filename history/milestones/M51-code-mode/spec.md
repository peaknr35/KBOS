---
id: M51
title: Code mode — find tools by need, script them in the sandbox
status: review
updated: 2026-10-30
---
# M51 — Code mode

## Goal
Agents stop carrying whole tool catalogs and every intermediate result in their context.

## What changed
- Fixed: connector and plugin tools were allowed but never shown to agents; `find_tools` now offers them by need.
- `tools/codemode.py`: `find_tools`, `run_tool_script` (sandbox + one-time token + gateway), `gateway_call` and its
  limits; `api/routes_gateway.py`; migration 0028 `tool_sessions`; `[sandbox] gateway_url` (compose: `http://api:8787`);
  a doctor line; the probe lists the gateway as token-guarded public.

## Done when
- [x] A catalog stays out of the prompt (14 connector tools: ~1,800 tokens → ~40); find_tools returns the right one.
- [x] The gateway refuses approval-needing, computer, unlisted, over-limit and expired calls (`test_codemode.py`).
