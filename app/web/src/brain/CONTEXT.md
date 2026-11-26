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
| Bright dot (bigger than a neuron) | a brain inside this one: a subfolder (projects at the top), sized by its folder; pulses on its own events. **Click it** to dive in: that folder's brain is built exactly like this one (M40) | `/api/brains?id=` children + events' `scope` |
| Faint line between dots | a nerve: the two brains share official terms or a wiki page compiled from both; a signal runs along it when an answer draws on both (M41) | `/api/brains/nerves`, usage `cited_scopes` |
| SENSES tab | what the brain on screen sees, hears, touches, tastes, smells, and learned over 30 days: real items or "nothing yet" (M41) | `/api/brains/senses`, `/api/brains/learning` |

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
| `BrainCanvas.tsx` | React wrapper, lazy-loads three.js, boot screen, region card; `mode`: `presence` (Home: a quiet corner brain, "Look inside"), `full` (`/brain`), `dimmed` (behind other screens) |
| `ItemReader.tsx` | Reader for a clicked neuron / wiki page / document: content, wiki links, backlinks, sources, "Compile into wiki", "Save to wiki" |
| `panels.tsx` | HUD: neural stats (stored / metabolism / now), regions · thoughts · context ledger |
| `brain.css` | Shell, glass panels, rail, drawers, HUD styles |
| `BrainMap.tsx` | the brain map (M40): the brains inside the one you're in as packed circles (`d3-hierarchy`), tap to go in; on Pocket and `/brainmap` |
| `SensesPanel.tsx` | the SENSES tab (M41): five senses, 30-day learning, "Let this brain think once" |

## Which brain is on screen (M40)
`useBrainNav` (`bus.ts`) holds it. `feed.ts` fetches that brain's stats (`/api/brain?brain=`) and child brains, and
fires, logs and counts only its events (`inBrain`). A child's event pulses its dot. Every level uses the same
`BrainScene`; `setBrainScale` sets the camera distance from the folder's size, and `grow()` flies it in.

## Clicking a neuron
`scene.pick()` finds the nearest lit neuron (≤ 9px). Lit neurons are the first `lit` of each region's shuffled list, so
"neuron n of lit" is stable; the server maps it to item `floor(n·total/lit)` of that region's fixed order
(`REGION_ITEMS` in `api/routes_brain.py`). Knowledge order = wiki pages first, then documents, newest first.

## Invariants
- Never add motion that isn't caused by an event or a real number. If you can't name its data source, don't draw it.
- Server events are the single source for the ledger in personal mode (no double counting from the chat stream).
- three.js stays lazy-loaded (`import("./scene")`); `lowPower` (phones, ≤4 cores) drops bloom and point count.

## Work here (the contract)
- **Load:** this file, then the one screen, component or module the change needs.
- **Skip:** `../components/`, `../graphview/`, `../lib/`, `../screens/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Change the one file; requests go through `src/lib/api.ts`.
    2. Run `npm run build` in `app/web` (typecheck + bundle).
    3. Open the screen in the browser and check it.
- **Outputs:** the changed source, built by `npm run build`.
- **Human check:** The owner opens the screen: it shows what changed, and shows bad news (what waits, what failed) as clearly as good news.

## Verify
`npm run build`; open the dashboard, ask a question: occipital → thalamus → hippocampus → temporal → broca fire in
order, the CONTEXT tab gets a row, and `/api/brain` `model_calls_24h` rises by 1.
