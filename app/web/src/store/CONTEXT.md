# app/web/src/store/ — client state (zustand)

| File | Owns | Persists to |
|---|---|---|
| `chat.ts` | chat threads + the running answer stream | sessionStorage |
| `research.ts` | run subscriptions with `Last-Event-ID` reconnect; live sessions | sessionStorage |
| `compare.ts` | compare-mode columns | sessionStorage |
| `settings.ts` | server URL, token, UI prefs | localStorage |
| `keys.ts` | BYOK provider keys | memory only, unless you tick "remember" |

The server is the source of truth; these are caches. Streams run inside stores so they keep going across screens.
