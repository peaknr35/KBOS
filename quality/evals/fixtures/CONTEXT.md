# evals/fixtures/ — made-up document sets that eval cases import

## Purpose
Small, invented companies' documents with the questions their staff ask, each paired with the document that answers
it. Eval cases import them into a fresh sandbox; nothing here is real or personal.

## File map
| File | Owns |
|---|---|
| `harbor.yaml` | 5 documents of a plumbing company and the M68 routing gate: 13 answerable questions (greeting-first, "tell me about", 3-word forms) that must be cited, 3 general ones that must stay general; `test_harbor_routing.py`, `ops/scripts/fresh_install_check.py` |
| `retrieval-northwind.yaml` | 8 documents of a cleaning company (two price sheets dated only 2026-03-01 and 2026-09-01) and 22 questions with their gold document; eval case `retrieval-recall` |

## Invariants
- Made-up names only (Northwind, Harbor, CleanCo). No real clients, no secrets.
- A question's gold document is the one that answers it; when two could, the question names the time.

## Verify
`kbos eval run --provider stub --only retrieval-recall`
