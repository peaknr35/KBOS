## Unreleased — Trust benchmark (M61)

- **`kbos trustbench`**: 100 cases asking whether you can trust what memory knows (right fact, stale fact, planted
  instructions, what you didn't say). KBOS at its default: **78% on the held-out cases**, and 0 of 25 planted
  instructions came back. Method and numbers: `docs/benchmark.md`. The same cases run on Mem0 and Letta through
  `ops/benchmarks/`.
- **"review" now means: your word counts, others wait.** A change you state ("I moved to Berlin") applies, two
  things you said that disagree are both shown as DISPUTED, and anything from another AI tool, a document or an
  agent waits for your approval.
- Memory picks up more of what you say about yourself, recognises more ways of saying something changed, reads
  tools' "the user …" as about you, and never stores a password or PIN stated as a value.

