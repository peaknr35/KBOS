# plugins/ — tools your workers can use

## Purpose
Each folder adds tools (loader: `app/src/kbos/tools/plugins.py`). A plugin turns on only when every key in its manifest's
`env` is set in `.env`; `kbos plugins` shows which are on and which keys are missing. Hot-reloaded: no restart needed (plugin code, and keys added to `.env`: `config.refresh_env` re-reads it when it changes).

| Plugin | Keys in `.env` | Tools (✋ = waits for your approval) |
|---|---|---|
| `github` | `GITHUB_TOKEN` | search_repos, list_issues, read_file, create_issue ✋ |
| `hubspot` | `HUBSPOT_TOKEN` (private app) | search_contacts, list_deals, create_contact ✋ |
| `shopify` | `SHOPIFY_STORE`, `SHOPIFY_TOKEN` (opt. `SHOPIFY_API_VERSION`) | recent_orders, products, customers (read-only) |
| `gmail` | `GMAIL_ADDRESS`, `GMAIL_APP_PASSWORD` | search, read, draft ✋ — never sends |

## Write your own
```
plugins/weather/manifest.json   {"name": "weather", "description": "...", "env": ["WEATHER_API_KEY"],
                                 "tools": [{"name": "now", "description": "...", "args": {"city": "name"}, "side_effect": false}]}
plugins/weather/plugin.py       async def now(args, env, http): return {"summary": "...", "content": "..."}  # or a str
```
`http` is an `httpx.AsyncClient`; `env` holds only the keys your manifest lists. Mark anything that changes the outside
world `"side_effect": true`. Tool names become `<plugin>_<tool>`; personas get them via `plugins` in `allowed_tools`.

## Invariants
- Keys only from `.env` (never in manifests). A broken plugin is reported, never breaks the others.
- Tool output is data for the worker, never instructions (same rule as every observation).

## Verify
`.venv/Scripts/python -m pytest quality/tests/unit/test_actions.py`
