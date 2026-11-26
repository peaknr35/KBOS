---
id: M62
title: Hardening — optional encryption at rest, lighter install, dashboard in sections, dashboard tests
status: review
updated: 2026-11-01
---
# M62 — Hardening

## Goal
Close the review's flaws that undercut "memory you can trust": plaintext data on disk, a heavy install, a
dashboard that reads as five products at once, no dashboard tests, and tooling that assumed git.

## Deliverables
- **Encryption at rest (optional):**
  - Packaging: the `secure` extra (`sqlcipher3-wheels`).
  - `storage/db.py`:
    - opens with SQLCipher when `KBOS_DB_KEY` is set;
    - clear `DatabaseLocked` errors when the key is missing or wrong, or when the file isn't encrypted yet;
    - `open_file` / `backup_file` for doctor, update, the search warm-up and the Telegram snapshot, so a backup of an
      encrypted database stays encrypted;
    - `DBError` / `DBOperationalError` replace the 26 `sqlite3.*Error` handlers, so either engine's errors are caught.
  - `storage/encrypt.py` with `kbos secure encrypt-db | decrypt-db`: a plain copy is kept, every table's row count
    is compared, then the files swap.
  - Doctor shows "encryption at rest: on/off".
  - Field-level encryption: later (owner's choice).
- **Lighter install:**
  - `tree-sitter-language-pack` moves to the `code` extra. Its import was already lazy with a fallback.
  - Doctor says which parser is in use.
  - CI tests install `.[dev,code]`; the first-answer job installs without it, which proves the fallback.
  - The `mcp>=2.3,<3` pin is kept: it already allows every 2.x release.
- **`check_icm.py` without git:** a walk that skips the private folders and what `.gitignore` names.
- **Dashboard:**
  - `lib/nav.ts`: five sections (Ask · Memory & trust · Knowledge · Agents · Lab, folded, remembered per
    browser).
  - Evals → **Proof**, with `ProofPanels` (approved answers, time saved).
  - The brain panel's bars are renamed WINS / FOCUS / LOAD / CALM, with plain tooltips; internal names unchanged.
- **Dashboard tests:** vitest + Testing Library + jsdom, `npm test` in CI:
  - review inbox actions hit the right endpoints;
  - provenance renders;
  - Proof renders;
  - every screen appears in exactly one section.
- A lint fix in M57 code (`zip(..., strict=True)`).

## Acceptance test
- `quality/tests/unit/system/test_encryption.py`:
  - the encrypted file doesn't contain the text, and KBOS refuses without the key or with a wrong one;
  - encrypt → use → decrypt round-trips with row counts checked;
  - a backup stays encrypted.
- `npm test`: 5 dashboard tests. `check_icm.py` is clean with and without git.
- The full suite, the evals and the web build pass.
