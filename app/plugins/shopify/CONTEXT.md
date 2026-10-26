# app/plugins/shopify/ — shopify tools for workers

| File | Owns |
|---|---|
| `manifest.json` | tool names, arguments, which ones change the outside world (`side_effect`), required keys |
| `plugin.py` | one async function per tool: `async def tool(args, env, http)` |

On when `.env` has: `SHOPIFY_STORE, SHOPIFY_TOKEN`. Tools: recent_orders, products, customers (read-only).
Rules and how to write your own: `../CONTEXT.md`. Verify: `.venv/Scripts/python -m pytest -q quality/tests/unit/test_actions.py`
