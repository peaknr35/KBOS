# notify/ — alerts on your phone (M27, Pocket Mission Control)

Your own Telegram bot tells you when something waits on you, and you answer from Telegram. Started by `kbos up`
(`notify_loop`); idle unless `[notify] telegram` is on (default "auto": on when `TELEGRAM_BOT_TOKEN` and a chat are in
`.env`). Guide: `docs/connect/phone.md`.

| File | Owns |
|---|---|
| `__init__.py` | `pass_once` (send each Inbox item once with buttons, edit to "Handled" when resolved, finished / failed runs, the daily-cap pause; quiet hours; no flood when first turned on), `handle` (a button → `answer_task` after an HMAC + own-chat check; a reply to a question answers it; `/inbox`), `poll_replies` (long polling, no webhook; a second poller turns replies off), `notify_loop`, `test_message` |

**Ledger:** `notify_sent` (migration 0018) records what went out, so nothing is sent twice. The button key lives in
`data/notify-secret` and the poll offset in `data/notify-offset.json`.
**Never:** messages are plain text (no markup from run goals); only your chat's updates are read.
**Verify:** `pytest quality/tests/unit/runtime/test_notify.py` · `kbos notify test`.

## Work here (the contract)
- **Load:** this file, then only the file(s) the change needs (the table above says which).
- **Skip:** `../api/`, `../board/`, `../brains/`, `../capsules/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Reproduce the behaviour in a test first, and see it fail.
    2. Change the one file; keep this folder's rules (above) true.
    3. Run Verify: `.venv/Scripts/python -m pytest -q` on the nearest test file; update this guide if a file's job changed.
- **Outputs:** the changed code plus its test.
- **Human check:** The owner runs the verify command and tries the one behaviour that changed; it must do what the change said, and nothing else may differ.
