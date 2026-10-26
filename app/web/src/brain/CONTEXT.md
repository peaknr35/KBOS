# web/src/brain — the living brain interface

## Purpose
The dashboard's main view: an anatomical 3D brain (three.js) where every region IS a KBOS subsystem.
Concept from NeuroLinked (a third-party project, kept locally in `references-private/`, not shipped); code is KBOS's own.

## The rule: nothing is decorative
| Visual | Means | Source of truth |
|---|---|---|
| Bright neuron | 1 real stored item (wiki page, document, memory, run, task, model call…). **Click it** to open that item in the reader | `/api/brain` counts → `regionCounts()`; item via `/api/brain/item?region&n&of` |
| Yellow lines between Knowledge neurons | `[[links]]` between wiki pages, shown only on request: a clicked Knowledge neuron, or a wiki page opened anywhere (Wiki screen, reader), shows its own links; focusing the Knowledge region shows an even sample of at most 1,500 (fainter as it grows). None otherwise | `/api/wiki/graph` `edges_idx` (refetched per 100 new pages) |
| Dim point | Anatomy scaffold only | — |
| Region firing % | That subsystem is working right now; decays to 0 when idle. Region labels show only while firing, needing you, hovered or focused (all counts stay in the right-hand list) | events below |
| Signal along a pathway | Data moving between subsystems (recall, search, evidence → writer…) | `/api/activity` SSE + chat stream |
| Cyan particles thalamus→brainstem | Context tokens fed INTO a model (count ∝ √tokens) | `usage` events `tokens_in` |
| Magenta particles brainstem→region | Tokens the model GENERATED for that role | `usage` events `tokens_out` |
| Brainstem heartbeat | The server answered a health/stats poll | `/api/brain` success |
| Blinking amber region | Needs you (question/approval) or an error | `question` / `error` events |
| Jobs (HUD → NOW) | Background imports/sync/labelling/wiki builds: progress bar, current file, ETA | `job` events + `/api/jobs` |
| Context ledger rows | One per model call: in/out, cost, latency, prompt parts, evidence cited vs sent, wasted tokens | `usage` + `context` events |

## Region ↔ subsystem
prefrontal = Director · parietal = Researchers · broca = Writer · cingulate = Verifier · temporal = Knowledge ·
hippocampus = Memory · thalamus = Context compiler · occipital = Input · motor = Tools · cerebellum = Workers ·
brainstem = Models · basal ganglia = Judge (Jev). Definitions + event mapping: `regions.ts`.

## File map
| File | Owns |
|---|---|
| `regions.ts` | regions, pathways, units, `eventToActions`, `chatStatusToActions`, `regionCounts`, maturity stage |
| `scene.ts` | `BrainScene`: point-cloud anatomy, glow shader, bloom, signals, token flow, labels, click/focus |
| `bus.ts` | `brainBus` (actions → scene) + `useBrainUI` (firing levels, thought stream, selection) |
| `feed.ts` | `/api/activity` + `/api/brain` subscriptions, heartbeat, context ledger store, chat hooks |
| `BrainCanvas.tsx` | React wrapper, lazy-loads three.js, boot screen, region card |
| `ItemReader.tsx` | Reader for a clicked neuron / wiki page / document: content, wiki links, backlinks, sources, "Compile into wiki", "Save to wiki" |
| `panels.tsx` | HUD: neural stats (stored / metabolism / now), regions · thoughts · context ledger |
| `brain.css` | Shell, glass panels, rail, drawers, HUD styles |

## Clicking a neuron
`scene.pick()` finds the nearest lit neuron (≤ 9px). Lit neurons are the first `lit` of each region's shuffled list, so
"neuron n of lit" is stable; the server maps it to item `floor(n·total/lit)` of that region's fixed order
(`REGION_ITEMS` in `api/routes_brain.py`). Knowledge order = wiki pages first, then documents, newest first.

## Invariants
- Never add motion that isn't caused by an event or a real number. If you can't name its data source, don't draw it.
- Server events are the single source for the ledger in personal mode (no double counting from the chat stream).
- three.js stays lazy-loaded (`import("./scene")`); `lowPower` (phones, ≤4 cores) drops bloom and point count.

## Verify
`npm run build`; open the dashboard, ask a question: occipital → thalamus → hippocampus → temporal → broca fire in
order, the CONTEXT tab gets a row, and `/api/brain` `model_calls_24h` rises by 1.
