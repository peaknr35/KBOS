# app/src/kbos/brains/ — a brain of brains (M40–M41)

## Purpose
Every folder is a brain built exactly like the big one: the same twelve regions doing the same jobs, lit neurons that
are its real items, activity from its own events. Only its size differs, set by its folder. The root brain is all of
KBOS; a project folder is a brain inside it; a subfolder is a brain inside that, down to folders that only hold files.

## Start here
- `scope.py` — brain ids (`all`, `project:<name>[/<sub/folder>]`, `client:<name>`), the scope an event belongs to,
  and `Filter`: the SQL predicates that limit any query to one brain.
- `stats.py` — `/api/brain`'s numbers for one brain. The root returns exactly the old numbers.

## File map
| File | Owns |
|---|---|
| `scope.py` | ids, parents, `event_scope()` (explicit scope → the document → the run's spec scope), `doc_scope()`, `project_root()`, `Filter` (docs, events as an index range, memories, runs, cards) |
| `tree.py` | `node(id)`: child brains (subfolders, or projects at the root) with sizes and "active now", breadcrumbs; lazy, cached 2 min |
| `stats.py` | `brain_stats(svc, id)`: every field `/api/brain` has, limited to the brain (evals stay whole-brain) |
| `senses.py` | `senses()`: sight, hearing, touch, taste, smell, each its latest real items or "nothing yet"; `learning()` per day |
| `nerves.py` | edges between sibling brains: shared vocabulary terms, wiki pages compiled from both |
| `reflect.py` | optional background thinking: `[brains] reflect`, local models only, capped, writes a labelled "thought" insight |

## Inputs → outputs
- **Reads:** documents (`project`, `location`), events (`scope`, migration 0025), memories / insights / work records
  (`scope`), runs (the `**Scope:**` line), vocabulary term links, wiki metadata.
- **Writes:** `events.scope` (via `runtime/events.py`, `storage.activity`) and `insights.scope`; with reflect on, one
  thought insight per interval.
- **Served by:** `api/routes_brain.py` (`/api/brain?brain=`, `/api/brains`, `/senses`, `/learning`, `/nerves`, `/think`,
  `/api/activity?brain=`, `/api/brain/item?brain=`).

## Invariants
- Nothing is decorative at any level: every number, glow and sense line comes from a table or an event.
- A parent hears everything below it; a sibling never hears its sibling.
- Old events have no scope and belong to the root only; nothing is back-filled by guesswork.
- Background thinking never runs on a cloud model, never past `daily_cap` or the daily budget, and is off by default.

## Work here (the contract)
- **Load:** this file, then only the file(s) the change needs (the table above says which).
- **Skip:** `../api/`, `../board/`, `../capsules/`, `../cli/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Reproduce the behaviour in a test first, and see it fail.
    2. Change the one file; keep this folder's rules (above) true.
    3. Run Verify; update this guide if a file's job changed.
- **Outputs:** the changed code plus its test.
- **Human check:** The owner runs the verify command and tries the one behaviour that changed; it must do what the change said, and nothing else may differ.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/system/test_brain_tree.py quality/tests/unit/system/test_brain_senses.py` ·
`kbos eval run --provider stub` (`brains-*`)
