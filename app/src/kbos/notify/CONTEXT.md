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
**Verify:** `pytest quality/tests/unit/test_notify.py` · `kbos notify test`.
