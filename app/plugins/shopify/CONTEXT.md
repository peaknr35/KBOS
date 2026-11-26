# app/plugins/shopify/ — shopify tools for workers

| File | Owns |
|---|---|
| `manifest.json` | tool names, arguments, which ones change the outside world (`side_effect`), required keys |
| `plugin.py` | one async function per tool: `async def tool(args, env, http)` |

On when `.env` has: `SHOPIFY_STORE, SHOPIFY_TOKEN`. Tools: recent_orders, products, customers (read-only).
Rules and how to write your own: `../CONTEXT.md`. Verify: `.venv/Scripts/python -m pytest -q quality/tests/unit/runtime/test_actions.py`

## Work here (the contract)
- **Load:** this file, then only the file(s) the change needs (the table above says which).
- **Skip:** `../github/`, `../gmail/`, `../hubspot/`; anything this guide doesn't name.
- **Process:**
    1. Reproduce the behaviour in a test first, and see it fail.
    2. Change the one file; keep this folder's rules (above) true.
    3. Run Verify: `.venv/Scripts/python -m pytest -q` on the nearest test file; update this guide if a file's job changed.
- **Outputs:** the changed code plus its test.
- **Human check:** The owner runs the verify command and tries the one behaviour that changed; it must do what the change said, and nothing else may differ.
