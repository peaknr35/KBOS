# Routing (Layer 1)

| Request | Entry | Stops after |
|---|---|---|
| "is this repo safe?" | `rrs.py init <t> --name scan-only` → `run --until 02` | 02_scan |
| "explain this codebase" | init → `run --until 04` | 04_understand |
| "rebuild it as mine" | init → `run` | 13_deploy |
| "how does <feature> work in <app>?" | `investigate <target> "<question>"` → explain with evidence IDs → offer `recreate.md` | — |
| "what did we find last time?" | `inv list` / `inv show <id>`; after an update `inv rerun <id>` | — |
| "prompt for this repo" | `quick` → improve until `prompt_score.py` ≥ 90 | — |
| "turn this repo into an ICM workspace" | `icm` → `audit` the result | — |
| "is my folder ICM?" | `audit <folder>` | — |
| "share this workspace" | `pack` → `serve` | — |

Stage contracts: `stages/NN_name/CONTEXT.md`. Stage-specific rules: `stages/NN_name/references/`.
Shared rules: `shared/rules.md`. Investigations: `shared/investigate.md`. Settings: `$RRS_HOME/config/` (defaults in `_config/`).
GitLab, Bitbucket or offline: download an archive yourself (no clone) and pass the `.tar.gz`.

## Work here (the contract)
- **Load:** this file, then the kit's own `SKILL.md` or `START-HERE.md`, which says when each file here is read. If the task is in a subfolder (`_config/`, `scripts/`, `setup/`, `shared/`, `stages/`…), read that folder's guide next and stop reading here.
- **Skip:** `../discovery-to-scope/`, `../icm-architect/`, `../meeting-to-package/`, `../website-icm-architect/`; anything this guide doesn't name.
- **Process:**
    1. Change the kit here (the source), keeping stand-in names only.
    2. Rebuild the plugin: `kbos connect claude-code --plugin`.
    3. Run the kit's own example once.
- **Outputs:** one changed kit file; run outputs never go here (copy the kit out first).
- **Human check:** The owner runs the kit's example and stops at each review point it names.
