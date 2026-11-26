# .claude/skills/ — the `/kb-*` commands: every KBOS screen from a Claude conversation

One skill per dashboard screen, built as ICM stages. Each `SKILL.md` is a stage contract (Inputs, Process,
Outputs, Verify, Gate) that acts through the KBOS MCP tools. `kb-brain/` holds what they share.

| Folder | Command |
|---|---|
| `kb-brain/` | `/kb-brain [screen]`: opens any screen beside Claude. Also holds `CONTEXT.md` (routing: which command for what), `rules.md` (rules every command follows) and `open.ps1` (the side-window helper) |
| `kb-board/` | `/kb-board <title — context>`: an agent-ready card in Next that starts at once; `<card> <comment>` to redirect or revise; `waiting` / `approve` / `edit` for runs that wait on you |
| `kb-jobs/` | `/kb-jobs [run] [new direction]` |
| `kb-today/` `kb-memory/` `kb-knowledge/` `kb-files/` `kb-wiki/` | briefing, memory, grounded answers, file search, wiki |
| `kb-research/` `kb-council/` `kb-loop/` `kb-agents/` `kb-workers/` | start runs, council verdicts, the Loop, teams, what waits on you |
| `kb-connections/` `kb-evals/` | connector status, eval results |

## People, memory, projects and tasks (37 commands, M73)

Same shape as the commands above, but most call `kbos <command>` (rules.md, rule 11), and each opens with a
**What KBOS does here** note: the KBOS commands it runs on and what KBOS can't do, so no step is invented.

| Folder | Command | Runs on |
|---|---|---|
| `kb-person/` `kb-capture-person/` `kb-recall/` | people: look up, add from a source, "tell me about X" | `kbos contacts`, MCP `who` / `owed` / `recall` |
| `kb-meeting/` `kb-transcripts/` | meetings and promises; transcripts in from files | `kbos meeting import`, `kbos owed` |
| `kb-email/` | sort the inbox, label senders, draft replies | `kbos email` (Gmail, read-only) |
| `kb-digest/` `kb-dream/` `kb-keeper/` `kb-memory-keeper/` | saved sessions, the daily reconcile, the catch-up, the whole pass | `kbos inbox`, `kbos summary`, `kbos log`, MCP `sleep` |
| `kb-workspaces/` `kb-new-workspace/` `kb-import-workspace/` `kb-work-on/` `kb-fix-workspaces/` | project folders | `kbos workspace`, `kbos work-on` |
| `kb-setup/` `kb-update/` `kb-bootstrap/` `kb-resolve/` | install, update, move an install, re-home your edits | `kbos install`, `kbos doctor`, `kbos update` |
| `kb-connect/` `kb-google-accounts/` | plug a source in; Google sign-ins | `kbos connect`, `kbos google-auth` |
| `kb-plan/` `kb-execute/` | plan a feature, build from the plan | MCP `spec_start`, `kbos spec`, `kbos review` |
| `kb-task/` `kb-task-settings/` `kb-close/` `kb-wrapup/` `kb-commit/` `kb-workspace-git/` `kb-local-backup/` `kb-raise-issue/` `kb-fix-filing/` | task worktrees, closing, GitHub backup, issues, filing | plain `git` and `gh`: KBOS has no engine for these |
| `kb-gdocs/` `kb-gsheets/` `kb-gdrive/` | Google files, read-only | the `google` connector (community MCP server `workspace-mcp`), through a KBOS agent on the board |
| `kb-microsoft-accounts/` | Outlook, read-only | the `outlook` connector (community MCP server `@softeria/ms-365-mcp-server`), same way |
| `kb-mail-accounts/` | other mailboxes | **nothing in KBOS**: keeps the rules, needs a mail MCP server the owner adds |

The two connectors are registered per install (`kbos connect list`), off until the owner signs in and runs
`kbos connect on <name>`. Connector tools belong to KBOS's agents; a Claude conversation can't call them directly.

No separate dashboard command: `/kb-brain` already opens every screen, and rule 1 forbids starting or stopping KBOS.

To change how all commands behave, edit `kb-brain/rules.md` (the factory), not the commands.
Every command answers for the folder you run Claude in: that project and general items (rule 10). Add `all` for
every project.
To use them in every project, copy the `kb-*` folders to `~/.claude/skills/`.

## Work here (the contract)
- **Load:** this file, then the one skill, command or agent file the task names. If the task is in a subfolder (`kb-agents/`, `kb-board/`, `kb-brain/`, `kb-connections/`, `kb-council/`…), read that folder's guide next and stop reading here.
- **Skip:** `../agents/`, `../commands/`; anything this guide doesn't name.
- **Process:**
    1. A skill's `SKILL.md` is its contract: keep its `name`, `description` and `allowed-tools` valid YAML (quote a description that contains a colon).
    2. After a change, rebuild the plugin: `kbos connect claude-code --plugin`.
    3. Check it: `claude plugin validate ~/.kbos/claude-plugin/kbos`.
- **Outputs:** one skill, command or agent file.
- **Human check:** The owner runs the slash command once in Claude Code and it does what its description says.
