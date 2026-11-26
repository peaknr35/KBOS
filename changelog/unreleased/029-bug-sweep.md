## Unreleased — 24 bugs fixed

- The guard can't be tricked into reading secrets with Windows name tricks (`.env.`, `.env::$DATA`, `cat .env*`),
  and Git Bash paths can't reach a sibling company's folder.
- `kbos correct` now runs the same safety checks as `kbos remember`, and won't bring back a forgotten memory.
- A rule an AI tool adds (`lesson_add`) waits for you: `kbos lesson approve <id>`.
- Saved sessions always become proposals; names like Zürich and Peña are found in recall and answers.
- Wrong ids and missing files give one clear line (exit 1, HTTP 404) instead of a traceback or a false "done".
- Folder names with `#` or `%` no longer open the wrong database.

Details and the full list: [M74](../../history/milestones/M74-bug-sweep/spec.md).
