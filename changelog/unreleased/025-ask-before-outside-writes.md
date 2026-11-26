## Unreleased — the guard asks before writing outside your folder; people proposals in memory review

- With the guard on in Claude Code, a write outside the folder you're working in now asks you first (temp files
  and Claude's own folder never ask). Codex and Gemini CLI have no way to ask, so they keep the blocks only.
- People and actions that came from somewhere other than you now show in `kbos memory review`, next to memory
  proposals: `kbos memory approve <id>` or `reject <id>` works on both.
- `kbos contacts log "Jo Lane" "called about the renewal" --kind call` records contact; `kbos contacts show`
  gives the last one.
