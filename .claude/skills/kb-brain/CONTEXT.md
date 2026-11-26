# kb-* commands (Layer 1: routing)

One command per KBOS screen. Each is one stage with one job; its SKILL.md is its contract (Inputs, Process,
Outputs, Verify, Gate). Shared rules: `rules.md` (the factory). The window helper: `open.ps1`.

| If you want to | Command |
|---|---|
| Hand a task to an agent (title + context), see the board, comment to revise or redirect | `/kb-board` |
| Approve or change what an agent drafted / see what's waiting on you | `/kb-board waiting`, `/kb-workers` |
| Watch a run, or change its direction by number | `/kb-jobs` |
| Start the day | `/kb-today` |
| Recall, save, review memories | `/kb-memory` |
| Ask your notes / find files / read the wiki | `/kb-knowledge`, `/kb-files`, `/kb-wiki` |
| Research a goal / decide with the council / improve a draft until it passes / run a team | `/kb-research`, `/kb-council`, `/kb-loop`, `/kb-agents` |
| Check connectors / evals | `/kb-connections`, `/kb-evals` |
| See any screen beside Claude | `/kb-brain [screen]`, or `open` on any command |
| People, meetings, mail | `/kb-person`, `/kb-capture-person`, `/kb-recall`, `/kb-meeting`, `/kb-transcripts`, `/kb-email` |
| Catch memory up | `/kb-keeper`, `/kb-digest`, `/kb-dream`, `/kb-memory-keeper` |
| Project folders and tasks in them | `/kb-workspaces`, `/kb-work-on`, `/kb-task`, `/kb-close`, `/kb-wrapup` |
| Plan, then build | `/kb-plan`, `/kb-execute` |
| Install, update, connect | `/kb-setup`, `/kb-update`, `/kb-connect`, `/kb-google-accounts` |

The last five rows are the M73 commands; the full list and what each runs on is in `../CONTEXT.md`.

The board flow, as stages with gates:
`/kb-board <title — context>` (capture) → KBOS drafts constraints and Done when and starts at once (researcher →
writer → verifier) → **gate: read the draft; a comment changes course** → agent checks its own work → **gate: you read
the result** → `/kb-board <card> <comment>` (revise) → repeated fixes become a standing rule (`lesson_add`, on your yes).

## Work here (the contract)
- **Load:** this file, then the one skill, command or agent file the task names.
- **Skip:** `../kb-agents/`, `../kb-board/`, `../kb-connections/`, `../kb-council/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. A skill's `SKILL.md` is its contract: keep its `name`, `description` and `allowed-tools` valid YAML (quote a description that contains a colon).
    2. After a change, rebuild the plugin: `kbos connect claude-code --plugin`.
    3. Check it: `claude plugin validate ~/.kbos/claude-plugin/kbos`.
- **Outputs:** one skill, command or agent file.
- **Human check:** The owner runs the slash command once in Claude Code and it does what its description says.
