# packages/ — KBOS outside the Python app

| Package | What | Build / verify |
|---|---|---|
| `kbos-memory-js/` | TypeScript client + `kbos-memory` CLI for the memory API (remember, observe, recall, correct, forget, today, `contextFor`) | `npm install && npm run build`; `node dist/cli.js recall "x"` against a running server |
| `claude-plugin/` | Nothing tracked: the KBOS Claude Code plugin is built into `~/.kbos/claude-plugin/` (`KBOS_PLUGIN_DIR`) for this install: the kb-* skills, the ICM tools from `factory/kits/`, the MCP entry and hooks, all pointing at this install's Python | `python ops/scripts/build_claude_plugin.py`, then `claude plugin validate ~/.kbos/claude-plugin/kbos`; builder: `app/src/kbos/connectors/claude_plugin.py` |
| `obsidian-plugin/` | Obsidian plugin: Ask KBOS, send note, remember selection, insert today's briefing | `npm install && npm run build` → copy `manifest.json` + `main.js` to `<vault>/.obsidian/plugins/kbos/` |

Both are thin clients over the REST API — no memory or retrieval logic lives here (one home per behavior:
`app/src/kbos/memory`, `app/src/kbos/knowledge`). If an endpoint changes, update `src/index.ts` / `src/main.ts` in the same change.

## Work here (the contract)
- **Load:** this file, then the one screen, component or module the change needs. If the task is in a subfolder (`kbos-memory-js/`, `obsidian-plugin/`), read that folder's guide next and stop reading here.
- **Skip:** `../plugins/`, `../sandbox/`, `../src/`, `../web/`; anything this guide doesn't name.
- **Process:**
    1. Change the one file; requests go through `src/lib/api.ts`.
    2. Run `npm run build` in `app/web` (typecheck + bundle).
    3. Open the screen in the browser and check it.
- **Outputs:** the changed source, built by `npm run build`.
- **Human check:** The owner opens the screen: it shows what changed, and shows bad news (what waits, what failed) as clearly as good news.
