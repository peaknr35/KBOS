# app/web/public/ — files served as-is at the site root

Copied into `dist/` by Vite unchanged. The phone app (M27): `manifest.webmanifest` (name, icons, start at `/pocket`,
standalone), `sw.js` (caches only the app shell, never `/api/`), `icon-192.png` / `icon-512.png` /
`apple-touch-icon.png`. Linked from `index.html`; the worker is registered in `src/main.tsx` (production only).

## Work here (the contract)
- **Load:** this file, then the one screen, component or module the change needs.
- **Skip:** `../dist/`, `../node_modules/`, `../src/`; anything this guide doesn't name.
- **Process:**
    1. Change the one file; requests go through `src/lib/api.ts`.
    2. Run `npm run build` in `app/web` (typecheck + bundle).
    3. Open the screen in the browser and check it.
- **Outputs:** the changed source, built by `npm run build`.
- **Human check:** The owner opens the screen: it shows what changed, and shows bad news (what waits, what failed) as clearly as good news.
