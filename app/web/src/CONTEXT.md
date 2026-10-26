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
