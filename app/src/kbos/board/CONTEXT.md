# app/src/kbos/board/ — the shared board for people and agents

## Purpose
One list that you, your people and your agents all work: Inbox → Next → Doing → Waiting → Done. Human → human
(assign, share), human → AI (agent-ready + Next starts a run), AI → AI (an agent's `board_add` hands work on; external
AIs claim cards over MCP). The runtime, gates and verifier are the same as `kbos dispatch`; the board is the front.

## File map
| File | Owns |
|---|---|
| `__init__.py` | `Board` (`Services.board`): people + board-only tokens, cards, moves, labels, comments, `spec_for`, `_dispatch`, `sync_run`, `claim`, `share_text` |

## Inputs → outputs
Tables `people`, `board_tasks`, `board_comments` (migration `0014_board.sql`). A dispatched card creates a run
(`runtime.scheduler.create_run`, `run_id` set once); `scheduler.refresh_run` / `_finish_run` call `sync_run`, so the
card follows its run (done → Done with a result comment, waiting on you → Waiting, failed → Waiting).

## Rules
- `agent-ready` is permission; **Next** is the go signal. The label alone never starts anything.
- A card is dispatched only after `runtime.schemas.delegatable` passes; otherwise it goes to Waiting with what's missing.
- Only the owner starts agents (members and agents can't spend your budget), unless `[board] agents_may_dispatch`
  (then an agent's own handoff may start the next agent).
- A comment from the owner on a card whose run is waiting answers it; on a finished run it revises it (`revise_run`).
- Human assignees are never dispatched. External agents (persona `''`, e.g. `claude-code`) get no run: they `claim`.
- Board tokens: `kbos_board_…`, only the sha256 is stored, issued only when `KBOS_API_TOKEN` is set, accepted only by
  `api/routes_board.py` (`auth.board_person`). Members change cards assigned to them or added by them; viewers read.
- KBOS never messages people: `share_text` is for you to send.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/test_board.py quality/tests/integration/test_board_flow.py`
