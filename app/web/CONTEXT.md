# web/ — the dashboard (React + Vite + TypeScript)

## Purpose
The everyday UI: grounded chat, live research, compare mode, workers board, knowledge, memory, today, agents, evals,
settings. Talks only to `/api/*`. `npm run build` → `web/dist`, which FastAPI serves at `/` (one container).

## Layout
The living brain (`src/brain/`, read its CONTEXT.md) fills the screen. Ask floats over it with the HUD panels; every
other screen opens as a glass drawer over the dimmed brain. Nav = the icon rail (bottom dock on phones).
A client's KBOS (`[assistant]` name / organization / accent, sent as `brand` in `/api/config`) shows the client's
name in the tab title, rail letter and HUD header, and its accent colour; an empty profile is plain KBOS.
`[assistant] examples` (up to four, `brand.examples`) replace the home screen's try-it questions in `screens/Ask.tsx`.

## Start here
- `src/App.tsx` — shell: brain canvas, rail, HUD on `/`, drawers for other routes, config load, token prompt on 401.
- `src/lib/api.ts` — every request: base URL, bearer token, BYOK headers (`X-Provider`, `X-Provider-Key`), SSE.

## File map
| Path | Owns |
|---|---|
| `src/store/*.ts` | zustand stores. **Streams run inside stores**, so they keep going when you change screens. `chat`, `research`, `compare` persist to sessionStorage (survive reloads); `settings` to localStorage; `keys` only if "remember" is on |
| `src/store/research.ts` | durable-run subscriptions with `Last-Event-ID` reconnect; live (stateless) sessions |
| `src/lib/liveVoice.ts` | the cloud realtime voice's audio plumbing: mic → PCM 16 kHz over `/api/voice/live`, PCM 24 kHz playback, receipt after it played |
| `src/lib/sse.ts` | SSE-over-fetch parser (POST + headers, which EventSource can't do) |
| `src/lib/crypto.ts` | AES-GCM/PBKDF2 key-bundle export/import |
| `src/lib/types.ts` | TS mirrors of `factory/contracts/*.schema.json` |
| `src/components/` | Markdown (+ clickable `[S#]` citations), SourceCards, Timeline/StageBar, ExportMenu (Google Docs), ModelPicker, ui (toast, modal, menu) |
| `src/screens/` | one file per screen (`Wiki.tsx`: pages, compile, lint, log · `Jobs.tsx`: background jobs live + history + milestone log · `Knowledge.tsx`: Projects view ranked by last change · `Files.tsx`: Telegram storage list/upload/download/backup · `ContextLab.tsx`: suites, submitted-input preview, approve + run, per-measurement charts, exports) |
| `src/components/JobsPill.tsx` | top-centre pill on every screen while a background job runs → `/jobs` |
| `src/components/Assistant.tsx` | Home (M46): greeting, the one focus, what waits on you, today's loop, from `/api/memory/today` |
| `src/components/ChatHistory.tsx` | Home → History pill (hidden in public mode): past chats from `GET /api/conversations`, reopen one with its sources, delete one after a confirm (`DELETE /api/conversations/<id>`), error with Retry, empty state. `conversations.ts` maps a stored conversation to chat messages (also used by `TrustReview`'s "Open the chat") |
| `src/components/useMovable.ts` | drag any floating panel (brain HUD, jobs pill, breadcrumb, region card) anywhere; positions saved per browser (`kbos.layout`), "Reset layout" puts them back |
| `src/graphview/main.ts` | NOT part of the dashboard: the offline `graph.html` viewer for `kbos graphify`, built by `npm run build:graphview` into `app/src/kbos/graphify/viewer.js` (commit the built file); panels are built with the typed `el()` helper, never from HTML text |
| `src/styles.css` | design tokens (dark/light) + all component styles; responsive at 900px |

## Invariants
- The server is the source of truth; stores are caches. Never compute run status client-side.
- Keys never go anywhere except the `X-Provider-Key` header of a request to your KBOS server.
- Model-generated HTML is only shown in `<iframe sandbox="allow-scripts">` (served with a deny-all CSP).
- Timeline shows observable actions, labeled as such — never presented as private model reasoning.
- A failure is never shown as "nothing here" or an endless spinner: screens load with `src/lib/useLoad.ts` and show
  `LoadError` (with Retry) from `src/components/ui.tsx`. A `.catch(() => {})` that stays carries a `// quiet on purpose:` reason.
  `src/components/ErrorBoundary.tsx` catches render errors; an unknown address gets `NotFound`.

## Work here (the contract)
- **Load:** this file, then `src/App.tsx` or the one screen in `src/screens/`, and `src/lib/api.ts` for requests.
- **Skip:** `node_modules/`, `dist/`, `src/brain/` (the 3D scene) unless the task is the brain view.
- **Process:**
    1. Change the one screen or component.
    2. Keep requests in `lib/api.ts` (it sends `X-KBOS-Client: dashboard`).
    3. Run `npm run build`, then check the screen in the browser.
- **Outputs:** TSX changes plus a rebuilt `dist/`.
- **Human check:** The owner opens the screen and checks that bad news is visible (what waits, how long, what failed), not just the good counts.
- **System role:** The owner's main information channel. Whatever it doesn't show, the owner can't act on. It reads snapshots and 24 h windows, with no history over time yet.

## Verify
`npm run build` (typecheck + bundle). Dev: `npm run dev` (port 5173, proxies `/api` to 8787) + `kbos serve` + `kbos worker`.
Skip: `node_modules/`, `dist/`.
