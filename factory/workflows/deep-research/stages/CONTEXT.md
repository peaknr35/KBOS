# stages/ — the four research steps, in order

| Folder | Role | Reads | Writes (artifact kind) |
|---|---|---|---|
| `01-scope/` | director | your goal | `spec` (questions, crew, budget); can wait for your approval |
| `02-retrieve/` | researcher / coder / analyst (≤ 4 in parallel) | one spec question + `../references/evidence-rules.md` | `evidence` |
| `03-write/` | writer | all evidence | `report` with `[S#]` citations |
| `04-verify/` | verifier | report + evidence | `verification` (every citation checked) |

Numbering is the order. Each folder's `CONTEXT.md` is the exact contract the worker receives
(`app/src/kbos/context/compiler.py` loads it); schemas live in `factory/contracts/`.

## Work here (the contract)
- **Load:** this file, then the one file the task names. If the task is in a subfolder (`01-scope/`, `02-retrieve/`, `03-write/`, `04-verify/`), read that folder's guide next and stop reading here.
- **Skip:** `../references/`; anything this guide doesn't name.
- **Process:**
    1. Copy the nearest existing file as the starting point; keep its shape.
    2. No secrets here: name the env var; the value lives in `.env`.
    3. Run `kbos doctor` (and the eval or test this guide names), and read the rows for what you changed.
- **Outputs:** one config, rule or stage file.
- **Human check:** The owner reads the changed file and the doctor row: the system now behaves as the file says.
