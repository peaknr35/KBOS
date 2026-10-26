# packages/ — KBOS outside the Python app

| Package | What | Build / verify |
|---|---|---|
| `kbos-memory-js/` | TypeScript client + `kbos-memory` CLI for the memory API (remember, observe, recall, correct, forget, today, `contextFor`) | `npm install && npm run build`; `node dist/cli.js recall "x"` against a running server |
| `obsidian-plugin/` | Obsidian plugin: Ask KBOS, send note, remember selection, insert today's briefing | `npm install && npm run build` → copy `manifest.json` + `main.js` to `<vault>/.obsidian/plugins/kbos/` |

Both are thin clients over the REST API — no memory or retrieval logic lives here (one home per behavior:
`app/src/kbos/memory`, `app/src/kbos/knowledge`). If an endpoint changes, update `src/index.ts` / `src/main.ts` in the same change.
