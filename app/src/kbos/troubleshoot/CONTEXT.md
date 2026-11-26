# troubleshoot/ — guided troubleshooting from playbooks (M58)

## Purpose
A playbook (YAML) lists checks and possible causes. Readings rule causes in and out; KBOS names a cause only when
exactly one is left and its confirming check holds, otherwise it says which single check to make next. The model
never picks the cause. Why: an assistant that guesses a cause is worse than one that says "check the pilot light
next" (spec: `history/milestones/M58-troubleshooting/spec.md`).

## File map
| File | Owns |
|---|---|
| `__init__.py` | `Playbook`, `load`, `validate`, `assess`, `next_check` (cheapest useful check), `verdict` (cause / need_check / contradiction / no_cause), `render`, `available` / `find` / `match` |

## Inputs → outputs
In: playbooks from `data/playbooks/` (yours) and `factory/templates/troubleshooting/` (template + made-up demo;
yours win on the same id), and readings `{check_id: answer}`. Out: a verdict dict and its plain-words rendering.
Surfaces: `kbos troubleshoot`, `/api/playbooks`, MCP `troubleshoot` (read only), a hint in chat when a playbook fits.

## Invariants
- A cause is named only when it's the only one left AND its confirming check holds. Two confirmed → no cause named.
- Contradicting readings stop the walk. Every cause ruled out → hand it to a person.
- A fix is "a fix to try" with the check that shows it worked: never "proven". Saving it as an approved answer is a
  person's choice (`--approve`).
- A playbook with problems (`validate`) is never walked.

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
`.venv/Scripts/python -m pytest -q quality/tests/unit/runtime/test_troubleshoot.py` · `kbos troubleshoot --check no-hot-water`
