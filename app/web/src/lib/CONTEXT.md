# app/web/src/lib/ — plumbing, no UI

| File | Owns |
|---|---|
| `api.ts` | every request: base URL, bearer token, BYOK headers (`X-Provider`, `X-Provider-Key`) |
| `sse.ts` | SSE-over-fetch parser (POST + headers, which EventSource can't do) |
| `types.ts` | TS mirrors of `factory/contracts/*.schema.json` and API shapes |
| `format.ts` | dates, numbers, money |
| `nav.ts` | the dashboard's screens in five sections (M62): Ask · Memory & trust · Knowledge · Agents · Lab (folded) |
| `crypto.ts` | AES-GCM/PBKDF2 key-bundle export/import |
| `useLoad.ts` | the one way a screen loads its data: `useLoad(fn, deps, pollMs)` gives `data`, `error`, `loading`, `retry`, `reload`; a failed refresh keeps the last good data and sets `error`. Show the error with `LoadError` (`components/ui.tsx`), never as an empty state. Tests: `useLoad.test.tsx` |
| `motion.ts` | the one motion system (anime.js v4): `MOTION` timings and eases (calm, quick; a soft spring for what you touch), `enter`/`exit`, `startAutoEnter` (every `.fade`, card, toast, menu and modal eases in), `listIn` stagger (new items only), `useGlideNumber`/`useGlideBar`, `settleHome`, `fold`/`unfold`. Transform/opacity only. Reduced motion: the system setting, or `localStorage kbos.motion` = `on`/`off` |

## Work here (the contract)
- **Load:** this file, then the one screen, component or module the change needs.
- **Skip:** `../brain/`, `../components/`, `../graphview/`, `../screens/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Change the one file; requests go through `src/lib/api.ts`.
    2. Run `npm run build` in `app/web` (typecheck + bundle).
    3. Open the screen in the browser and check it.
- **Outputs:** the changed source, built by `npm run build`.
- **Human check:** The owner opens the screen: it shows what changed, and shows bad news (what waits, what failed) as clearly as good news.
