## Unreleased — KBOS plugs into every AI tool, and it's still your build

- **The history says which AI tried to change a fact.** A memory written by an AI tool now names it: "Cursor, through
  MCP", "Codex, through MCP", "Claude Code's handoff note, through MCP". It comes from the name the tool sends when it
  connects. Every AI tool still has the same trust: whatever it writes that would replace your fact waits for your yes.
  Older memories keep "an AI tool, through MCP".
- **A KBOS plugin for Claude Code.** `python ops/scripts/build_claude_plugin.py` builds one plugin with the /kb-*
  skills, the KBOS MCP server and its hooks, all running *your* KBOS install (no copy of KBOS inside). Then in Claude
  Code: `/plugin marketplace add <the printed folder>` and `/plugin install kbos@kbos`. If you already set up the hooks
  with `kbos connect claude-code --hook`, the plugin leaves them out so nothing runs twice.
- **Five ICM tools ship with KBOS** (`factory/kits/`), in the plugin too: icm-architect (by Jake Van Clief, MIT),
  website-icm-architect, repo-rebirth, and two kits, discovery-to-scope and meeting-to-package. The kits start from
  notes or a finished transcript; they don't record or transcribe.
- **Fixed:** `/kb-memory` could lose its settings (a colon in its description), and it couldn't save a memory because
  `remember` wasn't on its tool list.

