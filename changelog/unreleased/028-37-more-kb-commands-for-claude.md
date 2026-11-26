## Unreleased — 37 more `/kb-*` commands for Claude: people, meetings, mail, projects, tasks

The skill set written for Glitch now exists as KBOS commands, in the KBOS skill shape. Rebuild the plugin to get
them: `kbos connect claude-code --plugin`.

- **People, meetings, mail:** `/kb-person`, `/kb-capture-person`, `/kb-recall`, `/kb-meeting`, `/kb-transcripts`,
  `/kb-email`.
- **Memory catch-up:** `/kb-keeper`, `/kb-digest`, `/kb-dream`, `/kb-memory-keeper`.
- **Project folders and tasks:** `/kb-workspaces`, `/kb-new-workspace`, `/kb-import-workspace`, `/kb-work-on`,
  `/kb-fix-workspaces`, `/kb-task`, `/kb-task-settings`, `/kb-close`, `/kb-wrapup`, `/kb-commit`.
- **Plan and build:** `/kb-plan`, `/kb-execute`.
- **Install, update, connect:** `/kb-setup`, `/kb-update`, `/kb-bootstrap`, `/kb-resolve`, `/kb-connect`,
  `/kb-google-accounts`.
- **Backup and issues:** `/kb-workspace-git`, `/kb-local-backup`, `/kb-raise-issue`, `/kb-fix-filing`.

What to know before you lean on them:

- **Each one says what is missing.** Every command opens with a "Not in KBOS" note. Many Glitch features have no
  KBOS engine behind them (task worktrees, GitHub backup, the filing check), so those commands run plain `git` and
  `gh` one step at a time, with your yes before anything leaves the machine.
- **Five need an outside connector:** `/kb-gdocs`, `/kb-gsheets`, `/kb-gdrive`, `/kb-microsoft-accounts` and
  `/kb-mail-accounts`. KBOS does not read Google files, Outlook or IMAP mailboxes itself. The first four expect a
  connector named `google` or `outlook` (any MCP server you add with `kbos connect add`); they read through a KBOS
  agent on the board, and they are read-only until you widen the connector.
- **Two were not ported:** `dashboard` (`/kb-brain` already opens every screen) and `look` (themes for another
  product).
- **None has been run end to end yet.** They were written against `kbos --help` and the command docs, not tested in
  a live session.

The list and what each runs on: `.claude/skills/CONTEXT.md`.
