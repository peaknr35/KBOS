---
name: repo-rebirth
description: Safely replicate a GitHub repo, code archive, or live web app as the user's own clean-room rebuild — never cloning, installing, or running the original. Also investigates how any feature works in an app, Electron/JS bundle, native binary, repo or website, with cited evidence, screenshots and a clean-room recreate plan (CLI and MCP). Also turns any repo into a scored rebuild prompt or a ready-to-run ICM workspace, audits any folder against the ICM method, and packages ICM workspaces for multi-user deployment. Use for clone/rebuild/reverse-engineer requests, "how does X work in this app?", "rebuild prompt for this repo", "is this repo safe?", "audit/convert my folder to ICM", or sharing a workspace with a team.
---

# Repo-Rebirth (Layer 0)

An ICM factory. Each command below produces or checks an ICM workspace.
Scripts: `scripts/` (stdlib Python). Run data: `$RRS_HOME` (default `~/repo-rebirth-workspace`).

| You want | Command |
|---|---|
| Rebuild a product you own or whose licence allows it | `rrs.py init <target> --name New --rights own\|licence` then loop `rrs.py run` |
| How a feature works, with evidence | `rrs.py investigate <app\|binary\|repo\|url> "How does search work?" [--project ~/mine]` |
| Past investigations | `rrs.py inv list` · `inv show last` · `inv rerun <id>` · `inv verify <id>` |
| A scored rebuild prompt | `rrs.py quick <target> --name New --rights own\|licence` |
| An ICM workspace that rebuilds a repo | `rrs.py icm <target> --name New --rights own\|licence` |
| Audit any folder (changes nothing) | `rrs.py audit <folder>` |
| Share a workspace with a team | `rrs.py pack <workspace>` then `rrs.py serve <zip>` |
| Check tools, connect agents (asks first) | `rrs.py doctor` · `rrs.py setup --guided` · `setup --undo` · `setup --log` |
| First-time settings | `rrs.py setup` |

Investigation workflow and how to read its results: `shared/investigate.md`. Routing detail: `CONTEXT.md`. Hard rules and what each tool can't prove: `shared/rules.md`. Read them before your first run.

## The loop
Every `rrs.py init` creates a full ICM workspace at `$RRS_HOME/runs/<slug>/`: a router, 13 numbered
stages with contracts, references, `_config/` and an `output/` per stage. `rrs.py run` reads each
stage's contract, checks its inputs exist, runs it, checks the outputs it promised exist, and records
provenance. Exit codes: 10 = do the agent task in `tasks/<stage>.md`, then `run` again;
11 = stop and show the user; 2 = hard stop, explain it; 0 = done.

## Guardrails (`scripts/guardrails.py`)
Whole-product rebuilds (quick, icm, run from stage 03) need `--rights own|licence`; ask the user which is true, never choose for them. `licence` needs a recognised open-source licence. Games: investigate mechanics only; no recreate plan or rebuild unless the user made the game. Questions about bypassing licences, DRM, anti-cheat, logins or other security controls are refused: tell the user why and offer the safe path. Never reword a refused question to get past the check.

## Never
Execute the source. Read the source during stage 07. Put code or copied prose in the spec.
Sign, approve, acknowledge, override or deploy for the user. Call a CLEAR scan "safe".
Present inferred or static evidence as observed runtime behaviour. Use `--runtime` unless the user asked for it.
