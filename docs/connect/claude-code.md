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

## Good to know
- No server needed for memory and knowledge tools. Research started with `dispatch` needs a worker running (`kbos up`).
- The bridge reads the same `.env` and `factory/config/settings.toml` as the dashboard.
- Make Claude use it without asking: add a line to your global `CLAUDE.md` such as
  "Before answering questions about my projects or preferences, check the kbos MCP tools."
- All tools and the HTTP transport: [mcp-reference.md](mcp-reference.md).
