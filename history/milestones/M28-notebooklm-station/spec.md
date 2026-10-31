---
id: M28
title: NotebookLM as a connector, and the Station view
status: review
updated: 2026-10-29
---
# M28: NotebookLM as a connector, and the Station view

## Goal
What M27 left for later:
- **NotebookLM as a connector** (the owner chose this). It goes through `notebooklm-mcp-cli`, which the owner installs
  and logs into.
- **The Station view:** StarNet's idea, where rooms are teams, hallways are handoff lanes and placed objects are tool
  grants. Only the idea is used: StarNet isn't installed or copied.

## What changed
1. **Connector allowlist and vouched read-only tools** (any server).
   - `ConnectorCfg.tools` sets which tools become worker tools.
   - `ConnectorCfg.read_only` lists tools KBOS treats as read-only when the server gives no hint.
   - `connectors.offered()` applies both to worker tools, sync checks, status, `kbos connect tools` and the API. The
     server's own hint is kept as `server_read_only`.
2. **The NotebookLM preset** (`connectors/notebooklm.py`, `preset = "notebooklm"`).
   - **Connecting:** `kbos connect notebooklm`, `POST /api/connectors/notebooklm`, or the Connections button. If
     `notebooklm-mcp` isn't found, it prints the two setup steps instead.
   - **Allowlist:** 14 of the server's 53 tools. No deletes, sharing, batch, pipelines or auth tools.
   - **Read-only:** the 8 plain read tools. `studio_status` isn't one, because it can rename an item.
   - **Sync** (`kbos connect sync notebooklm`, and the nightly `kbos sync`): notebooks → sources → raw text into
     knowledge (project = the notebook), plus each notebook's summary. One server process per pass, capped
     (`[notebooklm] max_sources`) and paced. The hash check skips unchanged text.
   - **`kbos notebook list|ask|studio`.** Studio makes an item, waits for it (`studio_timeout_s`) and saves the file in
     `data/notebooklm/`. Text items also get a vault page (new wiki type `notebooklm`).
   - **Doctor:** a NotebookLM row that flags a missing command or an expired sign-in. Docs:
     `docs/connect/notebooklm.md`.
3. **Seat tool grants.** A team seat may list `tools:`.
   - Each grant must be within its role's `allowed_tools` (`teams.grant_ok`). It's checked at save, at render and
     again at run time in the scheduler, so a grant can only narrow a worker.
   - `write_output` is still added for seats that owe files.
4. **The Station view.**
   - **Backend:** `teams.station` and `save_station`, served at `GET|PUT /api/teams/{key}/station`.
     - Rooms are seats and hallways are `after`. Positions are kept under `station.rooms`.
     - Saving writes your copy in `data/teams/`, never `factory/`.
     - Seats are stored in hallway order, and a circle of hallways, a self-hallway, an unknown seat or an out-of-role
       tool is refused.
   - **The `Station` screen:**
     - drag rooms to move them;
     - drag or tap tools from the shelf into rooms; the × removes one;
     - click a room's door, then the next room, to add a hallway; click a hallway to remove it;
     - rooms show live status while the team runs;
     - on a phone it shows a list with a "give this room a tool" picker.
     - The Agents screen opens a team from `?team=`.
5. **Fixed:** `npm run build:graphview` copied the dashboard's `public/` files (the PWA files and its CONTEXT.md) into
   the `graphify` package, overwriting `graphify/CONTEXT.md`. It now sets `publicDir: false`.

## Done when
- [x] Allowlist and `read_only` decide worker tools and sync eligibility.
- [x] Without the command installed, the setup steps appear and nothing is added.
- [x] Sync against a fake server (same tool names and result shapes): sources per notebook, unchanged ones skipped,
  the cap respected.
- [x] Ask, including a notebook name that matches nothing.
- [x] Studio: create → wait → download → `data/notebooklm/` + a vault page.
- [x] Seat grants narrow tools (also at run time), out-of-role tools are refused, circles are refused, and a save
  writes `data/teams/` only.
- [x] Evals: `station-grant-within-role`, `station-hallways-no-circle`.
- [ ] Live: the owner installs `notebooklm-mcp-cli` and runs `nlm login`; then `kbos connect notebooklm`, a sync and
  one report into the vault.

## Not done (on purpose)
- **No MCP Studio tool.** Making a Studio item takes minutes, longer than an AI client's tool call waits. Other AIs
  reach NotebookLM through workers' `notebooklm_*` tools or the CLI.
- **The Station edits existing seats** (hallways, tools, positions). Adding or removing seats stays in the YAML
  (`kbos team new`).
