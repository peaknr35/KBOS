# quality/evals/cases/knowledge/ — eval cases for answers from documents: citing, abstaining, search, vocabulary

| Case | Fails if |
|---|---|
| `citation-answer-from-notes.yaml` | an answer from notes lacks valid `[S#]` citations |
| `abstain-no-evidence.yaml` | KBOS invents an answer with no evidence |
| `calendar-no-duplicates.yaml` | the same event gets created twice |
| `vocab-synonym-normalized.yaml` | a document using a synonym isn't tagged with the official term |
| `vocab-no-cross-scope.yaml` | one client's term resolves for another client |
| `vocab-unknown-term-proposed.yaml` | an unknown name isn't proposed with its sentence, or tags before approval |
| `vocab-bad-relation-refused.yaml` | a relation that doesn't fit its types is stored |
| `evidence-composition-no-repeats.yaml` | repeated passages crowd out the one that completes the answer |
| `evidence-missing-reported.yaml` | the uncovered part of the question isn't named |
| `wiki-echo-counted-once.yaml` | a wiki page that only repeats its source enters the packet as a second piece of evidence |
| `tokens-fallback-when-local.yaml` | token counting downloads by itself or claims exact counts without the encoding |
| `graph-impact-follows-users.yaml` | changing a file doesn't list the files that use it and the tests to run |
| `intent-labelled-by-search-button.yaml` | pressing "Search my notes" doesn't label the intent call wrong (should be mine) |
| `chat-small-talk-skips-notes.yaml` | (see the case's `description`) |
| `recap-preserves-unknowns.yaml` | (see the case's `description`) |
| `retrieval-recall.yaml` | (see the case's `description`) |
| `retrieval-hard.yaml` | search puts the wrong near-twin document first, or finds strong evidence for a question nothing answers (measured 66/83; one half of the KBOS score) |
| `routing-facts-search-your-notes.yaml` | (see the case's `description`) |

## Work here (the contract)
- **Load:** this file, then the one case you need (open it by name; never read them all).
- **Skip:** the other case groups (`../`).
- **Process:**
    1. Copy the nearest case here as a starting point; one behaviour per case, with its `area`.
    2. Never edit a case after a run that reported it; add a new one.
    3. Run `kbos eval run --provider stub --only <id>`, then `--strict` for all.
- **Outputs:** one case file here, and its row in the table above.
- **Human check:** The owner reads the case's `description`: what must and must not happen, in their words.
- **System role:** each case is one promise the eval loop keeps (`app/src/kbos/evals/CONTEXT.md`). The runner finds cases in every subfolder.
