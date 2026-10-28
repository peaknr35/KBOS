---
id: M20
title: Shared board (human to human, human to AI, AI to AI)
status: review
updated: 2026-10-28
---
# M20 — Shared board

## Goal
The productivity-pack system inside KBOS: one board people and agents share (Inbox → Next → Doing → Waiting → Done),
where `agent-ready` + Next starts an agent, the result comes back to the card, a comment revises it, agents hand work
to each other, and capture takes seconds.

## Deliverables
- Migration `0014_board.sql` (people, board_tasks, board_comments); `app/src/kbos/board/` (`Services.board`).
- Dispatch through `schemas.delegatable` (bounce → Waiting), idempotent `run_id`; `scheduler` → `board.sync_run`.
- Worker tool `board_add` (Inbox by default; `[board] agents_may_dispatch`); MCP `board`, `board_add`, `board_move`,
  `board_comment`, `board_claim`.
- `api/routes_board.py` + `auth.board_person`: owner token or a board-only person token (hash stored; member/viewer).
- `kbos board`, `kbos task …`, `kbos people …`; WhatsApp `/task`, `/agent`, `/board`; briefing line.
- Dashboard Board screen (`app/web/src/screens/Board.tsx`), nav badge.
- `docs/concepts/board.md`.

## Acceptance test
- `quality/tests/unit/test_board.py`, `quality/tests/integration/test_board_flow.py` pass.
- `kbos eval run` passes on the stub (case `board-bounce-vague-task`).

## Human check
Owner adds one real card with `--agent --next`, watches it reach Done on the Board screen, comments to revise it,
and sets `status: done`.
