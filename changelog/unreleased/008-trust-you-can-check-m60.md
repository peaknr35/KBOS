## Unreleased — Trust you can check (M60)

- **Where a memory came from, with a link.** `kbos memory why <id>` and the Memory screen say each source in words
  ("you said it in a chat on …", "an AI tool, through MCP") and open the chat it came from. AI tools see who said
  each memory, its trust and confidence over MCP.
- **Edit & keep, or reject.** What an AI tool proposes waits in Memory → Review: keep it, keep your own wording
  instead (`kbos memory edit`), or reject it so it's never used (`kbos memory reject`). Conflicts show both sides.
- **Still true?** Facts you haven't confirmed in 180 days (`[memory] confirm_after_days`) are asked about in
  `kbos today`, the Still true? tab and `kbos memory confirm`; meanwhile recall marks them "unconfirmed since …".
- **How this answer was made.** Every answer lists the memories and documents it used, and what it left out and why
  (replaced, disputed, waiting for your approval, injected instructions). `kbos ask "…" --why`, under each answer, and
  over MCP.
- **Take your memory with you.** `kbos memory export` (JSON, or `--format md` for Markdown files); `kbos import-memory`
  brings it back exactly.
- **`kbos memory health`** counts what weakens trust right now, with the fix for each.
- **A plain privacy notice** at setup (pick local / hybrid / cloud), in `kbos doctor` and on the Settings screen.
- Setup and the README now start with connecting your AI tool.

