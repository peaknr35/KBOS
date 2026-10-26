# packages/obsidian-plugin — Obsidian plugin

`src/main.ts` = the whole plugin (commands, ask modal, settings tab); `manifest.json` = Obsidian metadata.
Uses `requestUrl` against `/api/chat`, `/api/knowledge/notes`, `/api/memory`, `/api/memory/today`.
Build: `npm run build` → `main.js` (gitignored). Install steps: `README.md`.
