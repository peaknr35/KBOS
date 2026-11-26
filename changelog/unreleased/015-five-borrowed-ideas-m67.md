## Unreleased — Five borrowed ideas (M67)

- **A reasoning gate before anything ships.** `kbos grade reasoning-gate <file | run>` asks eight questions (what would
  prove the claim wrong, what nobody asked for, what is still unchecked). The verifier now flags work the spec didn't
  ask for (`scope`) and writes what is still unchecked into the report as "Not yet checked". `kbos review` flags
  changes the commit messages don't ask for, and tests or migrations claimed but missing. The voice rubric checks six
  signs of flattened writing; publish safety checks whether details still identify someone after the names are gone.
- **Context packs.** When the material a worker needs would fill more than half its model's window, it gets a pack:
  ids, paths, numbers and hard rules copied word for word, a short gist of each source, and where to find the full
  text. Under half, nothing changes. Set windows in `[models] context_windows`; send task shapes to models in `[routes]`.
- **Work that goes stale says so.** Each result records what it was made from. Rerun a step and everything made from
  the old result is marked stale (kept, never deleted or rerun on its own). Checks are recorded by kind: structure,
  relationship, outcome.
- **Options that lost still teach.** Each council option that lost is kept as a note marked
  `SYNTHETIC COUNTERFACTUAL`, shown as `[note, COUNTERFACTUAL]`, never treated as a fact.
- **The session observer (log-only).** With `[observer] on = true` and `kbos connect claude-code --hook`, KBOS notices
  when a session changes subject or goes in circles and prepares one short pointer, always including something from
  outside the project. It only records what it would have said until you label 50 offers and 70% were useful
  (`kbos observer status | label | speak`).
- Sleep's own syntheses now say "(Sleep synthesis, not a stated fact.)".

