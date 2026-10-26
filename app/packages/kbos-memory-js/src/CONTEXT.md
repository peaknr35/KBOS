# kbos-memory-js/src/ — the TS memory client

| File | Owns |
|---|---|
| `index.ts` | `KbosMemory` class: remember, observe, recall, correct, forget, today, `contextFor` → `/api/memory*` |
| `cli.ts` | `kbos-memory` command wrapping the class (`KBOS_URL`, `KBOS_API_TOKEN` from the environment) |

Thin client only; behavior lives in `app/src/kbos/memory/`. An endpoint change updates `index.ts` in the same commit.
Verify: `npm run build` in `app/packages/kbos-memory-js/`.
