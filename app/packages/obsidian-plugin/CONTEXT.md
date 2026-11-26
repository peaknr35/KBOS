# packages/obsidian-plugin — Obsidian plugin

`src/main.ts` = the whole plugin (commands, ask modal, settings tab); `manifest.json` = Obsidian metadata.
Uses `requestUrl` against `/api/chat`, `/api/knowledge/notes`, `/api/memory`, `/api/memory/today`.
Build: `npm run build` → `main.js` (gitignored). Install steps: `README.md`.

## Work here (the contract)
- **Load:** this file, then the one screen, component or module the change needs. If the task is in a subfolder (`node_modules/`, `src/`), read that folder's guide next and stop reading here.
- **Skip:** `../kbos-memory-js/`; anything this guide doesn't name.
- **Process:**
    1. Change the one file; requests go through `src/lib/api.ts`.
    2. Run `npm run build` in `app/web` (typecheck + bundle).
    3. Open the screen in the browser and check it.
- **Outputs:** the changed source, built by `npm run build`.
- **Human check:** The owner opens the screen: it shows what changed, and shows bad news (what waits, what failed) as clearly as good news.
