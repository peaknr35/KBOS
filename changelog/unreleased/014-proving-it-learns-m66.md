## Unreleased — Proving it learns (M66)

- **Exceptions stay exceptions.** "For the Harbor project I prefer cloud hosting" is kept for Harbor only, and
  "just this once…" is kept as a one-off note. Neither replaces or disputes your general preference. "From now on…"
  still does. Claims show their exceptions next to them: "our apps run local-first · exception (project:Harbor): …".
- **Memory that arrives on its own.** `kbos context` prints what an AI tool should know for the folder you're in,
  with a source on every line and nothing from other projects. `kbos connect claude-code --hook` makes every new
  Claude Code session start with it. It shows you the change first and asks; `--remove` undoes it.
- **Standing questions.** `kbos standing add "What's our hosting stance?" --scope project:Harbor`. Sleep proposes a
  fresh answer when its sources change. Your approved answer only changes when you approve the new one. AI tools can
  read approved answers (MCP `standing_answers`) but not change them.
- **Does it learn? Measured.** A learning bake-off checks five things after a reset: consolidation, a correction
  holding, no leaks between projects, a purge that leaves nothing behind, and four kinds of conflict. The trust
  benchmark has a fifth kind, exceptions. `docs/comparison.md` puts KBOS next to seven other tools, with
  the evidence for every KBOS cell and where it's weaker.
- "I prefer tabs for indentation" followed by "from now on I prefer spaces for indentation" now replaces it.

