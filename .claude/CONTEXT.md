# .claude/ — Claude Code project config

- `commands/icm-architect.md` — `/icm-architect`: runs `factory/playbooks/icm-architect.md` (inspect → propose → approve → migrate).
- `skills/` — the `/kb-*` commands (`/kb-board`, `/kb-jobs`, `/kb-brain`, …): every dashboard screen from a Claude conversation, as ICM stage contracts over the KBOS MCP tools.
- `agents/jev.md` — `jev` subagent: designs/reviews TypeSafe Jev questions + thresholds (`app/src/kbos/judge/`).
- `launch.example.json` — dev preview config: an offline demo server (stub model, separate `data/demo/`) on :8790.
  Copy it to `launch.json` (yours, machine-specific, not published) to use it with Claude Code's preview.

## Work here (the contract)
- **Load:** this file, then the one skill, command or agent file the task names. If the task is in a subfolder (`agents/`, `commands/`, `skills/`), read that folder's guide next and stop reading here.
- **Skip:** `../KB OS/`, `../_archive/`, `../app/`, `../changelog/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. A skill's `SKILL.md` is its contract: keep its `name`, `description` and `allowed-tools` valid YAML (quote a description that contains a colon).
    2. After a change, rebuild the plugin: `kbos connect claude-code --plugin`.
    3. Check it: `claude plugin validate ~/.kbos/claude-plugin/kbos`.
- **Outputs:** one skill, command or agent file.
- **Human check:** The owner runs the slash command once in Claude Code and it does what its description says.
