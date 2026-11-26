# memory/working/ — what's in mind for this task

One job: the small, temporary context for the task in hand. It is built per task by `context/compiler.py`
(`compile_context`: persona, stage contract, lessons, recall packet, evidence) and recorded in the context manifest;
`temp:` notes are refused by admission so nothing temporary becomes long-term.

- **Reads:** the task, `retrieval/recall.py`, `procedural/lessons.py`. **Writes:** nothing durable.
- **Human check:** a run's manifest shows exactly what was in mind (memory ids, lesson ids, evidence ids).
- **Load / Skip:** load `context/compiler.py` when changing what a worker sees; skip the rest of `memory/`.

## Work here (the contract)
- **Load:** this file, then only the file(s) the change needs (the table above says which).
- **Skip:** `../episodic/`, `../loop/`, `../metamemory/`, `../procedural/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Reproduce the behaviour in a test first, and see it fail.
    2. Change the one file; keep this folder's rules (above) true.
    3. Run Verify: `.venv/Scripts/python -m pytest -q` on the nearest test file; update this guide if a file's job changed.
- **Outputs:** the changed code plus its test.
- **Human check:** The owner runs the verify command and tries the one behaviour that changed; it must do what the change said, and nothing else may differ.
