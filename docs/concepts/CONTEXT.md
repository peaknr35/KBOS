# docs/concepts/ — how each part of the second brain works

Plain-language explanations for people; each links to the code folder whose `CONTEXT.md` holds the exact rules.

| Page | Explains | Code |
|---|---|---|
| [computer.md](computer.md) | what KBOS learns about this computer and the three access levels (read, commands, full) with their hard limits | `app/src/kbos/computer/` |
| [board.md](board.md) | the shared board: people and agents on one list, agent-ready + Next, comments revise, capture, board tokens | `app/src/kbos/board/` |
| [second-brain.md](second-brain.md) | context layer vs graveyard, start from pain, the layer ladder, scope and verify (dispatch gate, rubrics, revise) | `factory/rubrics/`, `app/src/kbos/runtime/` |
| [knowledge.md](knowledge.md) | importing files, smart import, projects, collections, cited answers | `app/src/kbos/knowledge/` |
| [memory.md](memory.md) | what gets remembered, provenance, corrections, recall budgets | `app/src/kbos/memory/` |
| [trust-and-claims.md](trust-and-claims.md) | trust levels, claims, releases and rollback, true delete | `app/src/kbos/memory/claims.py` |
| [decisions.md](decisions.md) | decision records, the verifier's reasoning check, premise-flip evals | `app/src/kbos/memory/decisions.py`, `app/src/kbos/runtime/roles.py` |
| [brain.md](brain.md) | sleep, synapses, insights, neuromodulators, the living-brain dashboard | `app/src/kbos/neuro/`, `app/web/src/brain/` |
| [wiki.md](wiki.md) | the LLM-maintained wiki of your projects | `app/src/kbos/wiki/` |
| [graph.md](graph.md) | project graphs: map a folder, explain / path / ask, EXTRACTED vs INFERRED | `app/src/kbos/graphify/` |
| [research.md](research.md) | director + crew research runs, approvals, tools and plugins | `app/src/kbos/runtime/`, `app/src/kbos/tools/` |

Read one page for the idea, then the code folder's `CONTEXT.md` if you are changing it.
