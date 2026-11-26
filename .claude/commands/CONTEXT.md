# .claude/commands/ — slash commands for Claude Code in this repo

| File | Command |
|---|---|
| `icm-architect.md` | `/icm-architect <area>` — inspect and propose an ICM restructure (never moves files before approval) |
| `graphify.md` | `/graphify <folder>` builds a project graph; `/graphify explain\|path\|ask …` queries it (`docs/concepts/graph.md`) |

To use one in every project, copy it to `~/.claude/commands/`.

## Work here (the contract)
- **Load:** this file, then the one skill, command or agent file the task names.
- **Skip:** `../agents/`, `../skills/`; anything this guide doesn't name.
- **Process:**
    1. A skill's `SKILL.md` is its contract: keep its `name`, `description` and `allowed-tools` valid YAML (quote a description that contains a colon).
    2. After a change, rebuild the plugin: `kbos connect claude-code --plugin`.
    3. Check it: `claude plugin validate ~/.kbos/claude-plugin/kbos`.
- **Outputs:** one skill, command or agent file.
- **Human check:** The owner runs the slash command once in Claude Code and it does what its description says.
