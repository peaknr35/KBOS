# app/web/src/ — dashboard source

| Path | Owns |
|---|---|
| `main.tsx` | mounts React + router |
| `App.tsx` | shell: brain canvas, icon rail, HUD on `/`, drawers for every other route, token prompt on 401 |
| `styles.css` | design tokens (dark/light) and all component styles |
| `brain/` | the living 3D brain (own `CONTEXT.md`) |
| `screens/` | one file per screen (own `CONTEXT.md`) |
| `components/` | shared UI pieces (own `CONTEXT.md`) |
| `store/` | zustand stores; streams live here so they survive screen changes (own `CONTEXT.md`) |
| `lib/` | API client, SSE parser, types, formatting, key-bundle crypto (own `CONTEXT.md`) |
| `graphview/` | not the dashboard: `main.ts` is the offline `graph.html` viewer for `kbos graphify` (`npm run build:graphview`) |

Rules for the whole UI: `../CONTEXT.md`. Verify: `cd app/web && npm run build`.

## Work here (the contract)
- **Load:** this file, then the one screen, component or module the change needs. If the task is in a subfolder (`brain/`, `components/`, `graphview/`, `lib/`, `screens/`…), read that folder's guide next and stop reading here.
- **Skip:** `../dist/`, `../node_modules/`, `../public/`; anything this guide doesn't name.
- **Process:**
    1. Change the one file; requests go through `src/lib/api.ts`.
    2. Run `npm run build` in `app/web` (typecheck + bundle).
    3. Open the screen in the browser and check it.
- **Outputs:** the changed source, built by `npm run build`.
- **Human check:** The owner opens the screen: it shows what changed, and shows bad news (what waits, what failed) as clearly as good news.
