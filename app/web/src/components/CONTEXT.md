# app/web/src/components/ — shared UI pieces

| File | Owns |
|---|---|
| `Markdown.tsx` | renders answers; `[S#]` becomes a clickable source link |
| `Sources.tsx` | source cards under an answer |
| `Timeline.tsx` | run timeline + stage bar (observable actions only, labeled as such) |
| `JobsPill.tsx` | top-centre pill on every screen while a background job runs → `/jobs` |
| `ModelPicker.tsx` | provider/model dropdown |
| `ExportMenu.tsx` | export a report (Markdown, Google Docs) |
| `WikiGraph.tsx` | Wiki screen's Connections map: top linked pages, or one page centred with what it links to / is linked from; clicking a page opens it (and lights it in the brain). Picks the subgraph; draws it in 3D, flat SVG if WebGL is missing |
| `wikigraph3d.ts` | the 3D map (three.js, lazy-loaded): deterministic force layout, turn/zoom/pan, hover lights a page's links, click to fly there, depth fog that follows the zoom |
| `ui.tsx` | toast, modal, menu primitives |
