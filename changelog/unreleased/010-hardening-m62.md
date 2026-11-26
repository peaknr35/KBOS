## Unreleased — Hardening (M62)

- **Encryption at rest, optional.** `pip install kbos[secure]`, `KBOS_DB_KEY` in `.env`, then `kbos secure encrypt-db`:
  the whole database file is encrypted, everything else works the same, backups stay encrypted. `kbos doctor` shows
  whether it's on.
- **A lighter install.** The tree-sitter parser pack is now optional (`pip install kbos[code]`); without it, code
  graphs use a lighter parser for languages other than Python.
- **The dashboard in five sections**: Ask · Memory & trust · Knowledge · Agents · Lab (folded away). Evals became
  **Proof**: approved answers and measured time saved sit above the evals. The brain panel's bars say what they
  measure (wins, focus, load, calm).
- **Dashboard tests** (`npm test`) run in CI, and `check_icm.py` works without git.

