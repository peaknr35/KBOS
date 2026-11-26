## Unreleased — Proof (M57)

- **Approved answers.** Make a good answer the official one (`kbos answers from <id>`, or write it with
  `kbos answers add`). Asked again, in other words too, KBOS gives it instantly, labelled "approved by you", with its
  sources. When a document it cites changes, it's held back for your re-check instead of going out stale. Only you
  approve.
- **Time saved, measured.** `kbos timer add … --baseline --minutes N` for the usual way, `kbos timer start` / `stop`
  with KBOS, `kbos timer report` for minutes saved, % faster, fixes that held, and cost per case. `--save` adds it to
  your proof folder for `kbos pitch`.
- **With vs without.** `kbos acceptance --compare` runs your own questions on the same model with and without your
  documents, scored the same way. `--save` keeps both numbers.
- **The trust ladder.** `[memory] trust_level` = gated / review / auto (new installs: review). `kbos memory ladder`
  shows your record and suggests the next level when you've earned it; it never moves on its own.

