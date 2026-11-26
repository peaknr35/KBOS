# app/src/kbos/board/ — the shared board for people and agents

## Purpose
One list that you, your people and your agents all work: Inbox → Next → Doing → Waiting → Done. Human → human
(assign, share), human → AI (agent-ready + Next starts a run), AI → AI (an agent's `board_add` hands work on; external
AIs claim cards over MCP). The runtime, gates and verifier are the same as `kbos dispatch`; the board is the front.

## File map
| File | Owns |
|---|---|
| `__init__.py` | `Board` (`Services.board`): people + board-only tokens, cards, moves, labels, comments, `spec_for`, `_dispatch`, `sync_run`, `claim`, `share_text`; brain wiring: `context` / `context_brief`, `_learn` (Done → memory), decision links, `from_insight`, `review_due_decisions`, `stale` |

## Inputs → outputs
Tables `people`, `board_tasks`, `board_comments` (migration `0014_board.sql`; `depends_on`, `complexity`, `spec_id` from `0026_task_graph.sql`). **Task graph (M42):** `blocked_by`, a move to Next/Doing waits while a dependency is open, `_unblock` moves a card to Next when its last dependency is Done, `next()` is the first unblocked card. A dispatched card creates a run
(`runtime.scheduler.create_run`, `run_id` set once); `scheduler.refresh_run` / `_finish_run` call `sync_run`, so the
card follows its run (done → Done with a result comment, waiting on you → Waiting, failed → Waiting).

## Wired into the rest of KBOS
- Reads: `knowledge.search` (notes, wiki), `memory.recall` (memories + approved claims), `decisions`, `runs`, other cards.
- Writes: one memory per finished card (`source=("kbos", "board:<id>")`), `decision_id` when a decision card's run drafts
  one, `activity(type="board")` for the brain view (`api/routes_brain.py` maps cards into the prefrontal region).
- Called by: `memory/loop/consolidate.py` (due decisions → review cards, stuck cards → insights), `memory/reports/briefing.py`.

## Rules
- The spec's *Context from your brain* holds names and ids only, never memory or note text (that would read as
  instructions); workers recall the text themselves inside `<memory>` / `<evidence>`.
- Teammates (board tokens) see only their own cards and never `context`; `people` hides contacts from them.
- `agent-ready` is permission; **Next** is the go signal. The label alone never starts anything.
- A card is dispatched only after `runtime.schemas.delegatable` passes. First, with `[board] auto_draft` (default on),
  `_fill` drafts what's missing (questions, constraints, Done when) with the cheap model from the title and `context`
  names (never note text), falling back to `DONE_WHEN` / `CONSTRAINTS`; it never overwrites what you wrote. `draft()`
  (`POST /api/board/cards/{id}/draft`, owner only) does it without starting. Still not ready → Waiting with what's missing.
- Only the owner starts agents (members and agents can't spend your budget), unless `[board] agents_may_dispatch`
  (then an agent's own handoff may start the next agent).
- A comment from the owner on a card whose run is waiting answers it; on a finished run it revises it (`revise_run`).
- Human assignees are never dispatched. External agents (persona `''`, e.g. `claude-code`) get no run: they `claim`.
- Board tokens: `kbos_board_…`, only the sha256 is stored, issued only when `KBOS_API_TOKEN` is set, accepted only by
  `api/routes_board.py` (`auth.board_person`). Members change cards assigned to them or added by them; viewers read.
- KBOS never messages people: `share_text` is for you to send.

## Work here (the contract)
- **Load:** this file, then `__init__.py` around the one method.
- **Skip:** `runtime/` internals unless a card dispatches a run.
- **Process:**
    1. Reproduce in `test_board.py`.
    2. Change the method; blocked cards can't move until their dependencies are Done.
    3. Run Verify.
- **Outputs:** code plus a test.
- **Human check:** The owner checks that a teammate's board token sees only their cards, and that an agent's draft waits for approval.
- **System role:** Holds the cards stock and the dependencies between cards. Balancing loop: a blocked card moves when its dependencies close. Gap (M70): it doesn't notice a blocker that was done somewhere else.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/runtime/test_board.py quality/tests/integration/test_board_flow.py`
