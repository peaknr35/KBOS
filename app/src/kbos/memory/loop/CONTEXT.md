# memory/loop/ — the background stages as code

One job: work done while you're idle. `consolidate.py` (sleep, a `Job`): auto-tags, synapses over the newest + some
older memories, decay (unused 30 days → −10%/day, < 0.05 pruned), near-duplicate / link / theme / stale insights,
board review cards, optional cheap-model synthesis, then claims + a release. `sleep_loop` runs it when idle.
Every stage of the loop and the function behind it: `factory/workflows/memory-loop/`.

- **Invariants:** never edits or deletes a memory's content; never runs while another job is busy.
- **Load / Skip:** load when changing consolidation; skip `semantic/store.py` internals.

## Work here (the contract)
- **Load:** this file, then only the file(s) the change needs (the table above says which).
- **Skip:** `../episodic/`, `../metamemory/`, `../procedural/`, `../reports/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Reproduce the behaviour in a test first, and see it fail.
    2. Change the one file; keep this folder's rules (above) true.
    3. Run Verify: `.venv/Scripts/python -m pytest -q` on the nearest test file; update this guide if a file's job changed.
- **Outputs:** the changed code plus its test.
- **Human check:** The owner runs the verify command and tries the one behaviour that changed; it must do what the change said, and nothing else may differ.
