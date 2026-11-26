# app/src/kbos/capsules/ — context capsules: one ID, any AI, a traceable history (M68)

## Purpose
Take your project context to another AI with one reference. A **receipt** is the ID every Claude Code answer gets (a
pointer, nothing saved). A **capsule** is what you keep when you or the AI say "save this context": labelled items, the
model, and the snapshot it continues. Another AI loads it by ID; apps that can't connect get a paste or CTP export.

## Start here
- `__init__.py` — save / load / history / revoke, the three renderings, shares, promote
- `receipt.py` — the Stop hook (`python -m kbos receipt --for-hook`) and reading a receipt's turn back

## File map
| File | Owns |
|---|---|
| `__init__.py` | `save` (immutable; `parent_id` makes versions), `get`/`load`/`listing`, `history` (a revoked ancestor shows `[revoked]`, a purged one `[gone]`), `revoke` (ends every share in one transaction; `purge` deletes), `render` (tagged, escaped evidence: `<prior_ai_suggestion status="unverified">`), `to_paste`, `to_ctp` (valid CTP 0.1), `share`/`shared` (token hash + an M65 grant `capsule:<id>`), `promote`, `from_turn` |
| `receipt.py` | `turns` (visible text only: thinking and tool blocks dropped), `record` (one line per answer: digests, never text), `read_turn` (match by answer digest, then question digest, near the recorded size, then the whole file), `last`, `find`, `prune` (30 days, never in the hook), `forget`, `main` |

## Inputs → outputs
In: items from the dashboard (`/api/capsules`), the CLI (`kbos capsule`), MCP `save_context`, or a receipt's transcript
turn. Out: rows in `capsules` / `capsule_shares` (migration 0043), receipt lines in `[paths] data_dir/receipts/`.

## May depend on / must not
- May use: `storage` (inside functions only, so `receipt.py` stays light), `runtime.grants`, `memory.metamemory.admission.SCOPE`,
  `session_brief` (settings path, project scope).
- Must not: write memories except through `promote` (you only: CLI and dashboard, never MCP); import providers, numpy or
  the CLI from `receipt.py`.

## Invariants
- Nothing becomes a capsule by itself; a receipt holds no answer text and the hook opens no database.
- A capsule never changes; an `ai_suggested` item is always shown as unverified and never enters recall, claims or sleep.
- `promote`: your words, decisions and constraints from a capsule KBOS read itself (receipt, dashboard, CLI) count as
  yours; an AI suggestion, or any label an AI tool chose, waits for review.
- Items are capped at 12,000 characters (the cut is marked), 40 items and 20 file references per capsule.
- Revoking ends every share at once; erasing a person (`privacy_erase`) removes their capsules and shares.

## Work here (the contract)
- **Load:** this file, then `__init__.py` (save, load, history, shares, promote) or `receipt.py` (the Stop hook).
- **Skip:** `memory/`, `knowledge/`; `receipt.py` must stay light (no providers, numpy or CLI imports).
- **Process:**
    1. Reproduce in `test_capsules.py` or `test_receipt_hook.py`.
    2. A capsule never changes; a new version is a new capsule with a `parent_id`.
    3. `promote` is the only path into memory, and only for the owner (never MCP). Run Verify.
- **Outputs:** code plus a test.
- **Human check:** The owner promotes one capsule: their own words become memories, and anything labelled `ai_suggested` waits in review.
- **System role:** A stock of saved contexts and receipts. Receipts are pruned after 30 days (when sleep runs); capsules never are. The labels (`you_said` vs `ai_suggested`) are how principle P7 holds when context moves between AI tools.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/memory/test_capsules.py quality/tests/unit/memory/test_receipt_hook.py`

## Read next only if needed
- `docs/concepts/context-capsules.md` — the idea in plain words
- `history/milestones/M68-context-capsules/spec.md` — why it is built this way, and the portability test
Skip: `memory/`, `knowledge/`
