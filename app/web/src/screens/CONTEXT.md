# app/web/src/screens/ — one file per screen

| File | What you do there |
|---|---|
| `Ask.tsx` | grounded chat with clickable `[S#]` citations (home, floats over the brain) |
| `Research.tsx` | start and watch a research run, approve the spec, read the report |
| `Compare.tsx` | the same question to several models side by side |
| `Connections.tsx` | connectors (status, test, sync, on/off, remove, + Connector, Import from Claude), this computer (access level, profile, scan, suggested folders) |
| `Board.tsx` | shared board: Inbox → Next → Doing → Waiting → Done, drag cards, agent-ready, assign, deliver-as + rubrics, Context-from-your-brain tab, comment to revise, share, add people + board tokens |
| `Workers.tsx` | live worker board, crew roles |
| `Knowledge.tsx` | sources, collections, Projects view ranked by last change, import |
| `Files.tsx` | Telegram storage: list, upload, download, backup |
| `Memory.tsx` | memories: search, correct, forget |
| `MemoryLayers.tsx` | trust, claims, releases, insights, sleep now |
| `Wiki.tsx` | wiki pages, Connections map (`components/WikiGraph.tsx`), compile, lint, log; opening a page lights it in the brain |
| `Today.tsx` | daily brief, handoff, board cards waiting on you, insights (+ Card puts one on the board), claims to review |
| `Jobs.tsx` | background jobs live + history |
| `Agents.tsx` | personas and their tools |
| `Evals.tsx` | eval runs, fixed / regressed vs the last run |
| `Settings.tsx` | server URL, token, models, BYOK keys, crew, plugins |

Every request goes through `../lib/api.ts`. New screen: add the file, a route in `../App.tsx`, and a row here.
