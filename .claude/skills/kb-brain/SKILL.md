---
name: kb-brain
description: KBOS brain: open the live brain (or any KBOS screen) beside Claude, with a short status; routes to the other kb- commands
argument-hint: "[screen: brain board today memory evals knowledge files wiki connections research workers council loop agents jobs compare station pocket contextlab settings map]"
allowed-tools: mcp__kbos__brain_state
---

KBOS brain: one stage, one job. Arguments: $ARGUMENTS
`open` → the screen `brain` beside Claude (rules.md, rule 9).

## Inputs
- Layer 1 (routing): `CONTEXT.md` in this folder, only if the user asks which command to use.
- Layer 3 (factory): `rules.md` in this folder: read it first.
- Layer 4: `$ARGUMENTS`.

## Process
1. Map the argument to a route: empty or `brain` → `brain`; `map` → `brainmap`; `home` → empty; `context lab` →
   `contextlab`; otherwise the screen name (board, today, memory, evals, knowledge, files, wiki, connections, research, workers, council, loop, agents, jobs, compare, station, pocket, contextlab, settings).
   Close spellings count ("work" → workers). An unknown name → show the list and stop.
2. Run `powershell -NoProfile -ExecutionPolicy Bypass -File "<this skill's base directory>/open.ps1" <route>`.
3. For the brain, add two lines from `mcp__kbos__brain_state` (what is stored; model calls and cost in 24 h).

## Outputs
- The helper's line plus the status. If the page asks for an API token: paste `KBOS_API_TOKEN` from KBOS's `.env` into
  it once (the window remembers it). You never read or type the token.
- Inside the window, the left sidebar and the X ("Back to the brain") change screens; the `/kb-*` commands act on each
  screen from the conversation.
