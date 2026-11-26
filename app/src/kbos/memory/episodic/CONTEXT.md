# memory/episodic/ — what happened

One job: an append-only record of each attempt: the task, what was used, the outcome code observed, your feedback in
your words, and the agent's interpretation kept apart as a guess. Episodes are the evidence lessons and attribution
cite. (M29 phase B: `episodes.py`, `feedback.py`.)

`work.py` (M37) is the capture step of the learning loop: a run that finishes done becomes one **work record**
(brief, done-when, deliverable, rubric verdicts, decisions), its deliverable searchable in collection `work`;
`similar()` feeds "Similar past work" to the next task; every rubric verdict is kept (`rubric_verdicts`) for
`rubric_health()`. Failed runs stay episodes only.

- **Writes:** `episodes` rows (never memories), `work_records`, `rubric_verdicts`, and the work document.
  **Human check:** the Memory screen lists episodes with outcomes; `kbos work` lists finished work.
- **Load / Skip:** load when changing what is recorded after an answer or run; skip `semantic/`.

## Work here (the contract)
- **Load:** this file, then only the file(s) the change needs (the table above says which).
- **Skip:** `../loop/`, `../metamemory/`, `../procedural/`, `../reports/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Reproduce the behaviour in a test first, and see it fail.
    2. Change the one file; keep this folder's rules (above) true.
    3. Run Verify: `.venv/Scripts/python -m pytest -q` on the nearest test file; update this guide if a file's job changed.
- **Outputs:** the changed code plus its test.
- **Human check:** The owner runs the verify command and tries the one behaviour that changed; it must do what the change said, and nothing else may differ.
