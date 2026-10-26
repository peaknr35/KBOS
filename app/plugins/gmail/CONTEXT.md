# app/plugins/gmail/ — gmail tools for workers

| File | Owns |
|---|---|
| `manifest.json` | tool names, arguments, which ones change the outside world (`side_effect`), required keys |
| `plugin.py` | one async function per tool: `async def tool(args, env, http)` |

On when `.env` has: `GMAIL_ADDRESS, GMAIL_APP_PASSWORD`. Tools: search, read, draft (waits for approval; never sends).
Rules and how to write your own: `../CONTEXT.md`. Verify: `.venv/Scripts/python -m pytest -q quality/tests/unit/test_actions.py`
