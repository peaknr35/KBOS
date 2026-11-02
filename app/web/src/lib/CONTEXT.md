# app/web/src/lib/ — plumbing, no UI

| File | Owns |
|---|---|
| `api.ts` | every request: base URL, bearer token, BYOK headers (`X-Provider`, `X-Provider-Key`) |
| `sse.ts` | SSE-over-fetch parser (POST + headers, which EventSource can't do) |
| `types.ts` | TS mirrors of `factory/contracts/*.schema.json` and API shapes |
| `format.ts` | dates, numbers, money |
| `nav.ts` | the dashboard's screens in five sections (M62): Ask · Memory & trust · Knowledge · Agents · Lab (folded) |
| `crypto.ts` | AES-GCM/PBKDF2 key-bundle export/import |
| `motion.ts` | the one motion system (anime.js v4): `MOTION` timings and eases (calm, quick; a soft spring for what you touch), `enter`/`exit`, `startAutoEnter` (every `.fade`, card, toast, menu and modal eases in), `listIn` stagger (new items only), `useGlideNumber`/`useGlideBar`, `settleHome`, `fold`/`unfold`. Transform/opacity only. Reduced motion: the system setting, or `localStorage kbos.motion` = `on`/`off` |
