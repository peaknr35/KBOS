# app/src/kbos/contextlab/ — Context Lab: which context actually works, measured (M34)

## Purpose
Run the same graded questions under different context strategies and compare quality, tokens, dollars and time.
It's also the **context audit** for a client: their documents (one KBOS project) plus their approved questions give
a tested context policy and a regression suite. Not the adapter lab (`lab/`, M30), which trains local models.

## Start here
- `runner.py` — `load_experiment`, `plan`, `preview` (no model calls), `run`, `list_labs`, `lab_detail`.
- `strategies.py` — what one request contains for each strategy; the shared instructions.

## File map
| File | Owns |
|---|---|
| `__init__.py` | `LabError`, `ANSWER_MARK` (the stub provider's cue) |
| `corpus.py` | suite loading (`quality/evals/contextlab/`, `data/contextlab/suites/`), a project as a corpus, hashing, file limits |
| `perturb.py` | `none`, `noise:N`, `add:<distractor>`, `drop:<doc>`, `injection`, `position:first/middle/last`, each recorded |
| `strategies.py` | `all`, `selected`, `selected_summary`, `summary_only`, `packet`, each optionally `+contracts` (the ICM folder) |
| `grade.py` | code-only grading: facts, verdict, blocking rule ids, abstention; a citation counts only if the quote is really in an allowed document |
| `runner.py` | trials (task × perturbation × strategy × repeat) in a seeded order, fresh requests, fixed or fresh summaries, artifacts |
| `report.py` | per strategy / perturbation / task numbers, task-resampled interval, CSV and Markdown exports |

## Inputs → outputs
A suite (or `project:<name>` + a tasks file) → `data/runs/<ctx-id>/`: `config.json`, `perturbations.json`,
`packets.json`, `summaries.json`, `trials/NNNN.json` (exact request, reply, usage, grade), `results.json`,
`report.json`, `status.json`. Surfaces: `kbos contextlab`, `/api/contextlab/*` (`api/routes_contextlab.py`), MCP
`context_lab`, the dashboard's Context Lab screen.

## May depend on / must not
- May use: `providers`, `storage.db` (ids, time), `evals.runner._sandbox` (the packet strategy's throwaway sandbox),
  `vocab.tagger._doc` (reading a project's documents).
- Must not: write to your brain's database (the packet strategy ingests into a sandbox), or let a model compute a
  reported number.

## Invariants
- The answer key (`expected`) never enters a request; the suite is hashed before a run.
- Every strategy gets the same instructions, question, model, temperature 0 and no history or cache.
- Over budget = `infeasible`, never truncated. Failures, refusals and malformed replies are kept and counted.
- A summary is written from the omitted (or all, for `summary_only`) documents only, counted once, reused across
  repeats unless `--fresh-summary`.

## Work here (the contract)
- **Load:** this file, then only the file(s) the change needs (the table above says which).
- **Skip:** `../api/`, `../board/`, `../brains/`, `../capsules/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Reproduce the behaviour in a test first, and see it fail.
    2. Change the one file; keep this folder's rules (above) true.
    3. Run Verify; update this guide if a file's job changed.
- **Outputs:** the changed code plus its test.
- **Human check:** The owner runs the verify command and tries the one behaviour that changed; it must do what the change said, and nothing else may differ.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/knowledge/test_contextlab.py` · `kbos eval run --provider stub`
(`contextlab-*` cases) · `kbos contextlab run launch-control --provider stub`

## Read next only if needed
- `docs/concepts/context-lab.md` — the method, what each strategy tests, how to run a client audit.
Skip: `lab/` (the adapter lab, unrelated).
