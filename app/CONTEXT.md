# app/ — the product code

## Purpose
Everything that runs: the Python backend, the dashboard, the outside clients, worker plugins, and the code sandbox.
Settings and rules it reads live in `../factory/`; your data lives in `../data/` (never in here).

## What's here
| Folder | Holds | Start at |
|---|---|---|
| `src/kbos/` | Python package `kbos`: API, CLI, runtime, memory, knowledge, providers, tools, wiki, MCP | `src/kbos/CONTEXT.md` |
| `web/` | React + Vite dashboard (the living brain), served by the API at `/` after `npm run build` | `web/CONTEXT.md` |
| `packages/` | TypeScript memory client + CLI, Obsidian plugin (thin clients over the REST API) | `packages/CONTEXT.md` |
| `plugins/` | drop-in worker tools (GitHub, HubSpot, Shopify, Gmail); on when their `.env` keys are set | `plugins/CONTEXT.md` |
| `sandbox/` | the container that runs model-written code with no internet | `sandbox/CONTEXT.md` |

## Depends on / must not
- `src/kbos/paths.py` is the only place that knows where folders are. Code never builds `ROOT / "..."` paths itself.
- `web/` talks only to `/api/*`; `packages/` only to the REST API. Behavior lives once, in `src/kbos/`.

## Work here (the contract)
- **Load:** this file, then only the file(s) the change needs (the table above says which). If the task is in a subfolder (`packages/`, `plugins/`, `sandbox/`, `src/`, `web/`), read that folder's guide next and stop reading here.
- **Skip:** `../KB OS/`, `../_archive/`, `../changelog/`, `../data/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Reproduce the behaviour in a test first, and see it fail.
    2. Change the one file; keep this folder's rules (above) true.
    3. Run Verify; update this guide if a file's job changed.
- **Outputs:** the changed code plus its test.
- **Human check:** The owner runs the verify command and tries the one behaviour that changed; it must do what the change said, and nothing else may differ.

## Verify
`.venv/Scripts/python -m pytest -q` · `cd app/web && npm run build`
Skip: `web/node_modules/`, `web/dist/`, `packages/*/dist/`.
