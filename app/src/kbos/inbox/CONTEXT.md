# app/src/kbos/inbox/ — save now, process later (M73 part 4)

## Purpose
When a Claude Code session ends or compacts, the hook saves the user's own messages from it, and nothing else. Later
(the idle sleep loop, or `kbos inbox process`) each saved file becomes memory proposals and a line in the day's log.
Saving is fast and can't fail the session; processing is where the work happens.

## Start here
- `process.py` — the atomic claim, the proposals, the receipt

## File map
| File | Owns |
|---|---|
| `save.py` | `python -m kbos inbox-save` (the SessionEnd / PreCompact hook): user text only (no compact summaries, no bash-mode blocks), redacted, written whole to `<data>/inbox/sessions/` |
| `process.py` | `claim` (rename: one run wins), `process` (observe each message with source `session`, receipt in `done/`, an `inbox` event the daily log shows), stale claims back to the queue after an hour |

## Inputs → outputs
A Claude Code transcript (JSON lines) → `<data>/inbox/sessions/<time>-<session>.json` → memory proposals,
`done/<file>.receipt.json`, and a "Saved sessions" line in the daily log.

## May depend on / must not
- May use: `paths`, `logging_setup` (redact) in `save.py`; `storage`, `memory` (through `svc.memory.observe`) in `process.py`.
- Must not import: providers or anything that calls a model in `save.py` (the hook must start fast and never block).

## Invariants
- Only the user's text is saved: never assistant text, tool output, or system reminders.
- Saved files are redacted and written whole (temp file, then rename).
- A file is processed by exactly one run (rename claim); two runs give one result.
- Messages go in with source `session` (medium trust): new things are proposals, planted instructions are refused.
- Receipts are counted by code, never written by a model.

## Work here (the contract)
- **Load:** this file, then the one module.
- **Skip:** `memory/` internals beyond `observe`; `connectors/claude_code.py` unless the hook install changes.
- **Process:**
    1. Write the failing case in `quality/tests/unit/memory/test_inbox.py`.
    2. Change `save.py` or `process.py`.
    3. Run Verify.
- **Outputs:** a change here and its test.
- **Human check:** after a session, `kbos inbox process` then `kbos memory review` shows things the owner actually said and wants kept.
- **System role:** a buffer stock between sessions and memory: inflow at each session end, outflow when processed. It decouples capture (fast, can't fail) from judgment (slow, reviewed), and ends in a balancing loop on the owner's review.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/memory/test_inbox.py`

## Read next only if needed
- `history/milestones/M73-personal-world/spec.md` — part 4
Skip: `data/`, `references-private/`
