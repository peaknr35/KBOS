## Unreleased — Your Gmail and your Claude Code sessions

- **Gmail, read-only.** `kbos connect gmail --account personal` signs you in once (Google asks only for read access),
  then `kbos connect sync gmail` and every nightly `kbos sync` bring your threads in, one document each. Quoted
  replies and HTML are cleaned up. Login codes, password resets and 2FA mail are never stored. Later syncs fetch
  only threads that changed. More mailboxes: run it again with `--account work`.
- **Claude Code sessions.** `kbos connect claude-code` reads `~/.claude/projects`: what you and Claude said, with tool
  output cut short. A session is read again only when it changes. Ask "how did we fix the login bug?" months later.
- **Keep sessions past 30 days.** Claude Code deletes old sessions by default; `kbos doctor` now tells you when to
  set `cleanupPeriodDays` (KBOS keeps its copy either way). Guides: `docs/connect/gmail.md`,
  `docs/connect/claude-code-sessions.md`.

