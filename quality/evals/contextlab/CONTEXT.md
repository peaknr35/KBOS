# quality/evals/contextlab/ — Context Lab suites that ship with KBOS

## Purpose
Benchmarks for Context Lab (`app/src/kbos/contextlab/`, M34): the same graded questions under different context
strategies. Your own suites go in `data/contextlab/suites/<name>/` with the same shape.

## File map
| Folder | Owns |
|---|---|
| `refund-policy/` | the demo: an exception in a second file, archived and draft distractors, one question to abstain on |
| `launch-control/` | the competition test: GO / HOLD / SCRUB from a fictional rulebook, with vs. without the ICM folder (`contracts/`) |
| `refund-court/` | a refund adjudicator: deadline day, a defect on an opened item, a recall beating final sale, a split order |

## A suite's shape
- `tasks.yaml`: `title`, `description`, `authority` (which source wins), `strategies`, `perturbations`, and `tasks`.
  Each task has `id`, `question`, `fact_keys` / `verdicts` (sent), `selected` (the documents a person would choose),
  and `expected` (the answer key: **never sent**).
- `documents/`: the corpus (.md / .txt). `contracts/` (optional): the ICM folder the `+contracts` strategies add.
  `distractors/` (optional): files a perturbation can add (`add:<file>`).
- `CONTEXT.md` files describe a suite and are never part of its corpus.

## Invariants
- The answer key lives only in `tasks.yaml` and is hashed with the suite before a run (`suite_sha256`).
- A changed suite is a new experiment: never edit a suite to make an old result look better.

## Work here (the contract)
- **Load:** this file, then the one case or result file you need (find cases by name, never by reading them all). If the task is in a subfolder (`launch-control/`, `refund-court/`, `refund-policy/`), read that folder's guide next and stop reading here.
- **Skip:** `../cases/`, `../fixtures/`, `../heldout/`; anything this guide doesn't name.
- **Process:**
    1. Copy the nearest case as a starting point; one behaviour per case.
    2. Never edit a case after a run that reported it; add a new one.
    3. Run `kbos eval run --provider stub --only <id>`, then `--strict` for all.
- **Outputs:** one case file (or one dated result file); nothing else.
- **Human check:** The owner reads the case's description: it states what must and must not happen, in their words.

## Verify
`kbos contextlab run <suite> --provider stub` · `.venv/Scripts/python -m pytest -q quality/tests/unit/knowledge/test_contextlab.py`
