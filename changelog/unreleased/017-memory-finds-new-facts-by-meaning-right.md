## Unreleased — Memory finds new facts by meaning right away

- **A memory is searchable by meaning the moment you save it.** Before, a new fact only got its embedding at the next
  `kbos embed` or nightly Sleep. Until then, "where do I live?" couldn't find "I moved to Berlin," because the two
  share no keyword. If the embedding server doesn't answer, saving still works and the vector is filled in later.
- **Setup turns on local search by meaning when it can.** If Ollama already has `nomic-embed-text`, `kbos install`
  proposes `embedding = "ollama/nomic-embed-text"` (free, stays on your computer) along with its other changes.
  If the model isn't there, setup prints the `ollama pull` command and never downloads it for you.
- **Share links stay out of the log.** Opening a saved-context share link no longer writes its token into
  `data/logs/kbos.log`. The log shows `/api/capsules/shared/[token]` instead. The token is what opens the link, and
  KBOS stores only its hash.

