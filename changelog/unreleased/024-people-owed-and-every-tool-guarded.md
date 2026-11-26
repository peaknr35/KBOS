## Unreleased — who you work with, what's owed, and the guard in every AI tool

- **People and what's owed.** `kbos contacts add "Sam Rivera" --org "Harbor Co" --alias Sam`, then
  `kbos owed add "send the quote" --to Sam --due 2026-11-20` (add `--them` when they owe you). `kbos owed` lists
  what's open both ways, including promises from your memory that have a due date. A name that fits two people
  asks "which one?". Anything that didn't come from you waits in `kbos contacts review`.
- **One view across companies, for you only.** `kbos owed --all` reads each company's own workspace and lists them
  side by side, without copying anything between them. The guard blocks it from inside a company's folder.
- **The guard in Codex, Cursor and Gemini CLI too.** `kbos connect codex --guard` (or `cursor`, `gemini`, `--all`).
- **A command manual that can't drift.** [docs/operations/commands.md](../../docs/operations/commands.md) is built
  from the CLI itself.

Details: [M73](../../history/milestones/M73-personal-world/spec.md).
