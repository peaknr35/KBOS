# stages/ — the four research steps, in order

| Folder | Role | Reads | Writes (artifact kind) |
|---|---|---|---|
| `01-scope/` | director | your goal | `spec` (questions, crew, budget); can wait for your approval |
| `02-retrieve/` | researcher / coder / analyst (≤ 4 in parallel) | one spec question + `../references/evidence-rules.md` | `evidence` |
| `03-write/` | writer | all evidence | `report` with `[S#]` citations |
| `04-verify/` | verifier | report + evidence | `verification` (every citation checked) |

Numbering is the order. Each folder's `CONTEXT.md` is the exact contract the worker receives
(`app/src/kbos/context/compiler.py` loads it); schemas live in `factory/contracts/`.
