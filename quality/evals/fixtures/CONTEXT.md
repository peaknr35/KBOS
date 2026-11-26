# evals/fixtures/ — made-up document sets that eval cases import

## Purpose
Small, invented companies' documents with the questions their staff ask, each paired with the document that answers
it. Eval cases import them into a fresh sandbox; nothing here is real or personal.

## File map
| File | Owns |
|---|---|
| `retrieval-northwind.yaml` | 8 documents of a cleaning company (two price sheets dated only 2026-03-01 and 2026-09-01) and 22 questions with their gold document; eval case `retrieval-recall` |
| `retrieval-brindle.yaml` | 40 documents of a bakery with two shops and a wholesale side (many near-twins) and 83 questions in staff wording: 69 with a gold document, 14 with `gold: null` (no document answers them); eval case `retrieval-hard` |

## Invariants
- Made-up names only (Northwind, Harbor, CleanCo, Brindle). No real clients, no secrets.
- A question's gold document is the one that answers it; when two could, the question names the time.
- `gold: null` means no document here answers it; the right result is evidence that is not strong.
- `retrieval-brindle.yaml` is the score agents push: never tune search on its questions one by one, and never edit a question after a run. Add harder ones in a new file.

## Work here (the contract)
- **Load:** this file, then the one case or result file you need (find cases by name, never by reading them all).
- **Skip:** `../cases/`, `../contextlab/`, `../heldout/`; anything this guide doesn't name.
- **Process:**
    1. Copy the nearest case as a starting point; one behaviour per case.
    2. Never edit a case after a run that reported it; add a new one.
    3. Run `kbos eval run --provider stub --only <id>`, then `--strict` for all.
- **Outputs:** one case file (or one dated result file); nothing else.
- **Human check:** The owner reads the case's description: it states what must and must not happen, in their words.

## Verify
`kbos eval run --provider stub --only retrieval-recall`
