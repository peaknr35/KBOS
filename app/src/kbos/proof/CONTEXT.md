# proof/ — numbers that show whether KBOS is worth it

## Purpose
Measured, never estimated: how long a question or case takes the usual way versus with KBOS, whether the fix held,
and what the assisted answers cost. Results become MEASURED claims in the next-yes proof folder, which `kbos pitch`
may use. (The with/without comparison on your own questions lives with acceptance in `onboard.py`.)

## File map
| File | Owns |
|---|---|
| `timing.py` | `start` / `stop` / `add` / `mark_recurred`, `report()` (medians, minutes saved, % faster, recurrence, cost per assisted case from `usage` events), `save()` via `onboard.add_evidence` |

## Inputs → outputs
In: timings a person starts, stops or enters (`kbos timer`, `/api/timings`). Out: the `timings` table (migration
0036) and, on `--save`, an evidence file + log row + claim rows in `data/next-yes/`.

## Invariants
- Every number comes from a person's action (a stop, a typed minutes value, "it came back"). No estimates.
- Only finished timings count. "Minutes saved" needs at least one baseline and one assisted case.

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
`.venv/Scripts/python -m pytest -q quality/tests/unit/test_timing.py`
