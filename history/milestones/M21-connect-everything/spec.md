---
id: M21
title: Connect everything (connectors, the computer, the business)
status: review
updated: 2026-10-28
---
# M21 — Connect everything

## Goal
KBOS is the one place you talk to: connect it to any service (the way Claude takes connectors), to this computer and
to your business systems, and it learns from all of it and acts on it, with every change waiting for your OK.

## Deliverables
- `app/src/kbos/connectors/`: any MCP server (stdio / HTTP) → tools `<name>_<tool>` (read-only run, others ask;
  `approval = "all"`; desktop control), sync of resources + read-only tools into knowledge, import from Claude Code /
  Claude Desktop (secrets → .env names; `--move-secrets`). `kbos connect …`, `/api/connectors`, MCP `connectors`.
- `app/src/kbos/computer/`: read-only profile (`kbos computer scan|suggest|show`), access levels read | commands |
  full (`kbos computer access`), tools `computer_info`, `file_list`, `file_read`, `shell_run`, `file_write`,
  `open_path`; allow/deny rules in `permissions.yaml` `computer:`.
- Connections screen (`app/web/src/screens/Connections.tsx`); `kbos doctor` computer + connectors lines; `kbos sync`
  runs connector sync and the computer scan.
- Docs: `docs/connect/connectors.md`, `docs/concepts/computer.md`.

## Acceptance test
- `quality/tests/unit/connect/test_connectors.py` (real stdio MCP server fixture) and `test_computer.py` pass.
- `kbos connect import` previews your Claude connectors without saving; `kbos computer scan` saves the profile.

## Human check
Owner picks a computer access level, imports or adds one real connector, syncs it, asks KBOS about the synced data,
and sets `status: done`.
