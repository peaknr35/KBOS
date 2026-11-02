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

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/test_phone.py` · setup: `docs/connect/iphone.md`
