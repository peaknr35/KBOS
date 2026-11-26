# Claude Code

## Connect (once)
In any terminal, with your KBOS folder's path:
```bash
claude mcp add kbos --scope user -- "<KBOS folder>/.venv/Scripts/kbos.exe" mcp
```
On macOS/Linux the command is `"<KBOS folder>/.venv/bin/kbos" mcp`. `kbos install` prints this line with your real
path filled in. `--scope user` makes KBOS available in every project; drop it to add it to the current project only.

Check: `claude mcp list` shows `kbos ✓ connected`. Inside a session, `/mcp` shows its tools and can reconnect it.

## Try it
- "What am I working on lately?" (uses `projects`)
- "What do you know about my preferences for reports?" (uses `recall`)
- "Search my notes for the ledger decision and cite the source." (uses `search_knowledge` / `ask`)
- "Remember that I prefer metric units." (uses `remember`; saved at medium trust, since Claude wrote it, not you.
  Raise it with *Trust it* on the Memory screen)

## Memory that arrives on its own (session-start hook)
MCP gives Claude memory when it thinks to ask. The hook gives it memory before you type: each new session starts
with a short brief for the folder it runs in.
```bash
kbos context                         # see the brief for this folder first
kbos connect claude-code --hook      # shows the exact change to ~/.claude/settings.json, writes it only after you say yes
kbos connect claude-code --remove    # undo
```
The brief holds this project's memories and approved standing answers (`kbos standing`), your top preferences,
promises due, open threads and facts due a "still true?". Every line names its source, and nothing from another
project or client is included. It is wrapped in `<evidence source="kbos-session-start">`, so Claude reads it as
data, not instructions. It reads SQLite only (no network, no model) and adds about 0.2 s to a session start. Without
a KBOS database, or if anything goes wrong, it prints nothing and the session starts normally.

The same command also adds a **Stop** hook (M68): every answer gets a receipt ID, shown as
`receipt rcpt_7F9K2Q · say "save this context" to keep it`. The receipt is only a pointer: the session file and digests
of the question and answer, never the text. To keep an answer as context another AI can load, run
`kbos capsule save --from rcpt_7F9K2Q`, or ask Claude to "save this context" (MCP `save_context`). Then use
`load_context("ctx_…")` in any connected tool. If your Claude Code version doesn't show the hook's message,
`kbos receipts --last` or MCP `latest_receipt` gives the ID. More: [context capsules](../concepts/context-capsules.md).

You install the hooks once. After that, `kbos up` keeps them current: it adds the hooks a new version brings and
fixes commands that point at an old Python, then tells you to restart Claude Code. It never adds hooks for
someone who hasn't installed them, or after `--remove`.

## Good to know
- No server needed for memory and knowledge tools. Research started with `dispatch` needs a worker running (`kbos up`).
- The bridge reads the same `.env` and `factory/config/settings.toml` as the dashboard.
- Make Claude use it without asking: add a line to your global `CLAUDE.md` such as
  "Before answering questions about my projects or preferences, check the kbos MCP tools."
- All tools and the HTTP transport: [mcp-reference.md](mcp-reference.md).

## Everything at once: the KBOS plugin
One plugin brings the /kb-* skills, the ICM tools (icm-architect, website-icm-architect, repo-rebirth,
discovery-to-scope, meeting-to-package), the KBOS MCP server and the hooks. It runs your KBOS install, with no copy
of KBOS inside.

```bash
kbos connect claude-code --plugin
```

It builds into `~/.kbos/claude-plugin` (set `KBOS_PLUGIN_DIR` to change it). Then in Claude Code:

```text
/plugin marketplace add ~/.kbos/claude-plugin
/plugin install kbos@kbos
```

- If Claude Code already has a `kbos` MCP server or the KBOS hooks, the plugin leaves them out, so nothing runs twice.
- Rebuild after `kbos update`: the plugin points at this install's Python.
- Each memory an AI tool writes names it in the history ("Claude Code, through MCP"). It still can't replace your facts
  without your yes.
