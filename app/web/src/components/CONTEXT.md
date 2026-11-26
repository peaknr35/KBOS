# app/web/src/components/ — shared UI pieces

| File | Owns |
|---|---|
| `Markdown.tsx` | renders answers; `[S#]` becomes a clickable source link |
| `Sources.tsx` | source cards under an answer |
| `Timeline.tsx` | run timeline + stage bar (observable actions only, labeled as such) |
| `JobsPill.tsx` | top-centre pill on every screen while a background job runs → `/jobs` |
| `Assistant.tsx` | Home (M46): greeting, the one focus, what waits on you, today's loop (from `/api/memory/today`) |
| `useMovable.ts` | drag any floating panel (brain HUD, jobs pill, breadcrumb, region card) anywhere; positions saved per browser (`kbos.layout`), "Reset layout" puts them back |
| `ModelPicker.tsx` | provider/model dropdown |
| `ExportMenu.tsx` | export a report (Markdown, Google Docs) |
| `RunFiles.tsx` | a run's delivered files: gallery, viewer, download one or all (.zip) |
| `WhatsNew.tsx` | the unseen CHANGELOG entries, once after an update |
| `Grants.tsx` | access that ends (M65): open grants with time left, End now, grant for one written job (Connections → This computer) |
| `ThisPhone.tsx` | this phone's access levels and status (M63), full on Connections, one line on Pocket |
| `ProofPanels.tsx` | the Proof screen's top (M62): approved answers and measured time saved |
| `TrustReview.tsx` | trust you can check (M60): `ReviewInbox` (keep / edit & keep / reject, conflicts side by side), `StillTrue`, `WhyModal` (sources with links, history), `HowMade` (how an answer was made) |
| `LessonsReview.tsx` | Today's weekly review: objectives, proposed / stale lessons (approve, retire), teach a lesson or an objective, the latest daily log |
| `WikiGraph.tsx` | Wiki screen's Connections map: top linked pages, or one page centred with what it links to / is linked from; clicking a page opens it (and lights it in the brain). Picks the subgraph; draws it in 3D, flat SVG if WebGL is missing |
| `wikigraph3d.ts` | the 3D map (three.js, lazy-loaded): deterministic force layout, turn/zoom/pan, hover lights a page's links, click to fly there, depth fog that follows the zoom |
| `Glide.tsx` | `GlideNum` (a number that counts to its new value) and `GlideBar` (a bar that eases, as scaleX), via `lib/motion.ts` |
| `ui.tsx` | toast, modal, menu primitives; `pressable(fn)` makes a clickable row work like a button (role, Tab, Enter, Space); `LoadError` (a failed load, with Retry; pair with `lib/useLoad.ts`); `NotFound` (the catch-all route) |
| `ErrorBoundary.tsx` | wraps the whole app in `main.tsx`: a render error shows what broke and a Reload button instead of a blank page |

## Work here (the contract)
- **Load:** this file, then the one screen, component or module the change needs.
- **Skip:** `../brain/`, `../graphview/`, `../lib/`, `../screens/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Change the one file; requests go through `src/lib/api.ts`.
    2. Run `npm run build` in `app/web` (typecheck + bundle).
    3. Open the screen in the browser and check it.
- **Outputs:** the changed source, built by `npm run build`.
- **Human check:** The owner opens the screen: it shows what changed, and shows bad news (what waits, what failed) as clearly as good news.
