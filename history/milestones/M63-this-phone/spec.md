---
id: M63
title: This phone — iPhone notes, ideas, reminders and calendar through Apple Shortcuts, with access levels
status: review
updated: 2026-11-01
---
# M63 — This phone

## Goal
The same choice for the iPhone that "This computer" gives for the PC: what KBOS may take from it, and what it may
suggest back. Notes, ideas, reminders and calendar come in through Apple Shortcuts over the tailnet.

## Deliverables
- **`[phone] access`**: `off | capture | sync | act`, default capture. Set it with `kbos phone access <level>`,
  `POST /api/phone/access`, or the dashboard.
- **`phone/`:**
  - `capture` uses the same path as Pocket;
  - `sync` turns a Notes folder into one document per note, upserted by title and created date, and a Reminders
    list and the next 7 days of Calendar into one document each, rewritten every time;
  - `outbox` / `mark` (act) suggest a promise coming due once, and the phone asks before adding it;
  - `status`.
- **Storage:** migration `0039_phone.sql` (`phone_syncs`, `phone_outbox`). Documents use source `phone` and
  project `iPhone`.
- **API:** `api/routes_phone.py`. Over the tailnet door, the Tailscale login signs the Shortcuts in, so no token sits
  on the phone.
- **Dashboard:** Connections gets a **This phone** section (four levels and the status). Pocket gets a one-line
  status and a "Memory to check" card (review inbox and still true?, sized for a phone).
- **Guide:** `docs/connect/iphone.md`, the three Shortcuts step by step (Save to KBOS, KBOS sync, KBOS reminders).

## Acceptance test
- `quality/tests/unit/connect/test_phone.py`:
  - each level refuses what's above it;
  - a synced note is searchable and updates in place;
  - a due promise is suggested once;
  - the level is saved.
- A dashboard test for Pocket's "Memory to check".
- Not tested here: the Shortcuts on a real iPhone. The owner builds them from the guide.
