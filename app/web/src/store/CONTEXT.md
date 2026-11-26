# app/web/src/store/ — client state (zustand)

| File | Owns | Persists to |
|---|---|---|
| `chat.ts` | chat threads + the running answer stream | sessionStorage |
| `research.ts` | run subscriptions with `Last-Event-ID` reconnect; live sessions | sessionStorage |
| `compare.ts` | compare-mode columns | sessionStorage |
| `settings.ts` | server URL, token, UI prefs | localStorage |
| `keys.ts` | BYOK provider keys | memory only, unless you tick "remember" |

The server is the source of truth; these are caches. Streams run inside stores so they keep going across screens.

## Work here (the contract)
- **Load:** this file, then the one screen, component or module the change needs.
- **Skip:** `../brain/`, `../components/`, `../graphview/`, `../lib/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Change the one file; requests go through `src/lib/api.ts`.
    2. Run `npm run build` in `app/web` (typecheck + bundle).
    3. Open the screen in the browser and check it.
- **Outputs:** the changed source, built by `npm run build`.
- **Human check:** The owner opens the screen: it shows what changed, and shows bad news (what waits, what failed) as clearly as good news.
