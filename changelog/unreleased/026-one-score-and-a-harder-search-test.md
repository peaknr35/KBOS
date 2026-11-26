## Unreleased — one score per eval run, and a search test with room to improve

`kbos eval run --provider stub` now ends with one line, the KBOS score, so two runs can be compared at a glance:

    KBOS score 0.798  (retrieval 0.795, memory held-out 0.800)

- **A harder search test.** The old one scored 22 of 22, so it could only go down. The new case, `retrieval-hard`,
  asks 83 questions over a made-up bakery's 40 look-alike documents. 14 of them have no answer in the documents, and
  there KBOS must not find strong evidence. First measured score: 66 of 83.
- **The score is not the pass rate.** It is the mean of two measured shares: the new search test and the held-out
  memory wordings. It costs nothing to run and uses no model.

What the score means and what is not in it yet: `quality/evals/CONTEXT.md`.
