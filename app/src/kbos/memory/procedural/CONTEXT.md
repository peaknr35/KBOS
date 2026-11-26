# memory/procedural/ — how to do things

One job: standing instructions that change how agents work. `lessons.py`: saved lessons (scopes all / role / team /
specialist) and objectives; `for_task` + `block` feed `context/compiler.py` before KBOS's rules; proposals from
recurring issues are never used until you approve them. `skills.py` (M38): skills learned from repeated **success**
(3 independent passed runs of the same shape → a proposed SOP; bodies in `skill_versions` via `semantic/store.py`
`save_skill`); `for_run` gives approved ones to workers. `failures.py` (M54): the mistake log, written for you on a reject, a revise, a
corrected answer or a rejected claim; `promote` (at sleep) turns a mistake seen twice, or one of severity 4+, into a
proposed lesson plus a draft eval case in `data/rules/`. Human check: Today's learning review, `kbos skill review`.

- **Human check:** Today's "Lessons to review"; retiring a lesson is the rollback.
- **Load / Skip:** load when changing how lessons are proposed, approved or used; skip `semantic/`.

## Work here (the contract)
- **Load:** this file, then only the file(s) the change needs (the table above says which).
- **Skip:** `../episodic/`, `../loop/`, `../metamemory/`, `../reports/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Reproduce the behaviour in a test first, and see it fail.
    2. Change the one file; keep this folder's rules (above) true.
    3. Run Verify: `.venv/Scripts/python -m pytest -q` on the nearest test file; update this guide if a file's job changed.
- **Outputs:** the changed code plus its test.
- **Human check:** The owner runs the verify command and tries the one behaviour that changed; it must do what the change said, and nothing else may differ.
