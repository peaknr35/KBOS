## Unreleased — Every folder explains itself, and the changelog is a folder

- **Every folder says how to work in it.** All 207 folder guides now carry a short contract: what to load, what to
  skip, the steps, what it produces and who checks it. The 105 one-file folders are explained by their parent's
  guide. The structure check fails if a guide lacks one, so it can't drift.
- **The changelog is a folder.** Each update is its own small file in `changelog/`, and `changelog/CHANGELOG.md` is
  built from them (`python ops/scripts/build_changelog.py`). What's new and `kbos update` read it as before. Updating
  from a copy made before this change won't list this version's notes in the preview; the notes show after the update.
- **Two big files are split.** `kbos` commands live in `cli/commands/` (six areas) and the AI-tool tools in
  `mcp/tools/` (six areas). Nothing behaves differently; an agent now reads one small file instead of a 3,500-line one.
- **Nine principles decide what gets built** (`docs/principles.md`), and two ideas are written down but not built
  until they earn it: the change guard (M71) and learning from a visible loss (M72).

