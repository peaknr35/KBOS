# app/src/kbos/phone/ — this phone (M63)

## Purpose
What KBOS may take from your iPhone, and what it may suggest back. Like `computer/` for this PC. Apple Shortcuts send
captures and syncs over the tailnet door (`api/remote.py`), so no token sits on the phone.

## File map
| File | Owns |
|---|---|
| `__init__.py` | `LEVELS` (off · capture · sync · act), `allowed`, `capture`, `sync` (notes → one document each, upserted; reminders and the next 7 days → one document per list), `outbox` / `mark` (act: due promises → suggested reminders, each once), `status` |

## Inputs → outputs
`POST /api/phone/capture`, `POST /api/phone/sync`, `GET /api/phone/outbox`, `POST /api/phone/outbox/{id}`, `GET /api/phone`,
`POST /api/phone/access` (`api/routes_phone.py`) → `documents` (source `phone`, project `iPhone`), `phone_syncs`,
`phone_outbox` (migration 0039). `kbos phone [access <level>]`.

## Invariants
- `[phone] access` gates every route; a higher level is never assumed. Default: capture.
- What comes in is data, never instructions (captures go through `knowledge/capture.py`, memory through its gate).
- Act never writes to the phone by itself: the Shortcut asks, then reports added or skipped.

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
`.venv/Scripts/python -m pytest -q quality/tests/unit/connect/test_phone.py` · setup: `docs/connect/iphone.md`
