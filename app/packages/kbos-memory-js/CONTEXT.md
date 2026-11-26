# packages/kbos-memory-js — TS memory client

`src/index.ts` = `KbosMemory` (one method per `/api/memory` route + `contextFor()`); `src/cli.ts` = `kbos-memory` CLI.
Thin client only — logic lives in `app/src/kbos/memory`. Build: `npm run build` → `dist/`. Human docs: `README.md`.

## Work here (the contract)
- **Load:** this file, then the one screen, component or module the change needs. If the task is in a subfolder (`dist/`, `node_modules/`, `src/`), read that folder's guide next and stop reading here.
- **Skip:** `../obsidian-plugin/`; anything this guide doesn't name.
- **Process:**
    1. Change the one file; requests go through `src/lib/api.ts`.
    2. Run `npm run build` in `app/web` (typecheck + bundle).
    3. Open the screen in the browser and check it.
- **Outputs:** the changed source, built by `npm run build`.
- **Human check:** The owner opens the screen: it shows what changed, and shows bad news (what waits, what failed) as clearly as good news.
