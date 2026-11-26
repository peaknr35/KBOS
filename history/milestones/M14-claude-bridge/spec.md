---
id: M14
title: Claude bridge (MCP)
status: review
updated: 2026-10-25
---
# M14 — Claude bridge (MCP)

## Goal
Any MCP client (Claude Code, Claude Desktop, Cursor, Windsurf, Codex) can use the second brain: search your
knowledge, recall and save memories, read the wiki, see today's brief, and dispatch research. The bridge starts
in under 3 seconds, even while a sync is writing to the database.

## Deliverables
- `kbos mcp` (stdio server, 18 tools) in `app/src/kbos/mcp/`
- read-only start: `storage.db.migrate()` only writes when a migration is pending
- connect guides: `docs/connect/` (tool reference: `docs/connect/mcp-reference.md`)

## Acceptance test
`.venv/Scripts/python -m pytest -q quality/tests/unit/connect/test_mcp.py`, then
`claude mcp add kbos -- <repo>/.venv/Scripts/kbos.exe mcp` and ask Claude Code "what am I working on?".

## Human check
Owner runs the acceptance test (or reads its output) and sets `status: done`.
