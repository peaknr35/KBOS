# app/web/src/screens/ — one file per screen

| File | What you do there |
|---|---|
| `Ask.tsx` | grounded chat with clickable `[S#]` citations (home, floats over the brain) |
| `Research.tsx` | start and watch a research run, approve the spec, read the report; the run's Files gallery |
| `Compare.tsx` | the same question to several models side by side |
| `Connections.tsx` | connectors (status, test, sync, on/off, remove, + Connector, Import from Claude), this computer (access level, profile, scan, suggested folders) |
| `Board.tsx` | shared board: Inbox → Next → Doing → Waiting → Done, drag cards, agent-ready, assign, deliver-as + rubrics, Context-from-your-brain tab, comment to revise, share, add people + board tokens |
| `Workers.tsx` | mission control: roster (each agent's state), Inbox (everything waiting on you, with the answer buttons), live lanes with a router line per card, specialist and fallback badges, Retry all failed |
| `Council.tsx` | convene a council, confirm the board, round-by-round seat cards, cruxes, the verdict with its score math, .md / print-to-PDF |
| `Station.tsx` | the Station view (M28): a team's seats as rooms, `after` handoffs as hallways (click a door, then the next room; click a hallway to remove it), a tool shelf to drag or tap into rooms; live seat status; a list on phones; Save writes your copy |
| `Loop.tsx` | the KBOS Loop: task + what done means, builder/judge pickers, live score bars per round, the judge's issues, the final draft |
| `Pocket.tsx` | the phone home (the installed app opens here): Inbox with buttons, roster, start a team or a loop, spend, the latest daily log |
| `Knowledge.tsx` | sources, collections, Projects view ranked by last change, import |
| `Files.tsx` | Telegram storage: list, upload, download, backup |
| `Memory.tsx` | memories: search, correct, forget |
| `MemoryLayers.tsx` | trust, claims, releases, insights, sleep now |
| `Wiki.tsx` | wiki pages, Connections map (`components/WikiGraph.tsx`), compile, lint, log; opening a page lights it in the brain |
| `Today.tsx` | daily brief, handoff, board cards waiting on you, insights (+ Card puts one on the board), claims to review; What's new after an update |
| `Jobs.tsx` | background jobs live + history |
| `Agents.tsx` | personas and their tools; the specialist catalog (search, star); Teams (run a team with its vars, schedule it) |
| `Evals.tsx` | eval runs, fixed / regressed vs the last run |
| `Settings.tsx` | server URL, token, models, BYOK keys, crew, plugins |

Every request goes through `../lib/api.ts`. New screen: add the file, a route in `../App.tsx`, and a row here.
