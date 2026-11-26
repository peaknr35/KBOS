# kbos-memory-js/src/ — the TS memory client

| File | Owns |
|---|---|
| `index.ts` | `KbosMemory` class: remember, observe, recall, correct, forget, today, `contextFor` → `/api/memory*` |
| `cli.ts` | `kbos-memory` command wrapping the class (`KBOS_URL`, `KBOS_API_TOKEN` from the environment) |

Thin client only; behavior lives in `app/src/kbos/memory/`. An endpoint change updates `index.ts` in the same commit.
Verify: `npm run build` in `app/packages/kbos-memory-js/`.

## Work here (the contract)
- **Load:** this file, then the one screen, component or module the change needs.
- **Skip:** `../dist/`, `../node_modules/`; anything this guide doesn't name.
- **Process:**
    1. Change the one file; requests go through `src/lib/api.ts`.
    2. Run `npm run build` in `app/web` (typecheck + bundle).
    3. Open the screen in the browser and check it.
- **Outputs:** the changed source, built by `npm run build`.
- **Human check:** The owner opens the screen: it shows what changed, and shows bad news (what waits, what failed) as clearly as good news.
