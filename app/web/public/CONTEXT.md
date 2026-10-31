# app/web/public/ — files served as-is at the site root

Copied into `dist/` by Vite unchanged. The phone app (M27): `manifest.webmanifest` (name, icons, start at `/pocket`,
standalone), `sw.js` (caches only the app shell, never `/api/`), `icon-192.png` / `icon-512.png` /
`apple-touch-icon.png`. Linked from `index.html`; the worker is registered in `src/main.tsx` (production only).
