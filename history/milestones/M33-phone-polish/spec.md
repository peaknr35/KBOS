---
id: M33
title: Phone polish — QR pairing without a token, quick capture, share target, Shortcuts recipes
status: review
updated: 2026-10-29
---
# M33 — Phone polish

## Goal
The PWA, Tailscale serving and Telegram alerts already existed (M27). This milestone makes getting the phone in and
getting things into KBOS one step each.

## What changed
- **QR pairing:**
  - `kbos remote qr` prints a QR code, and `kbos remote tailscale` prints one when it finishes. Settings → Your phone
    shows it (`GET /api/pocket/pair`), rendered with `segno`, a new pure-Python dependency.
  - The code holds the tailnet address only, never a token: your Tailscale login is what lets the phone in.
- **Quick capture** (`knowledge/capture.py`):
  - a Capture box on Pocket (`POST /api/pocket/capture`);
  - Share → KBOS through the manifest's `share_target`, which POSTs to `/pocket/share`, so nothing shared lands in a
    URL;
  - "Remember …" becomes a memory, anything else a `Captured: …` note; links are never fetched.
- **Docs:** `docs/connect/phone.md` covers the QR, capture, and Shortcuts / Tasker recipes for Remember, Capture, Ask
  and Today.
- **Cleanup:** the M29 alias modules (`memory/<module>.py`, `neuro/sleep.py`) are removed.

## Done when
- [x] Capture makes a note or a memory; empty input and bad links are refused.
- [x] The share target redirects back to Pocket.
- [x] The pairing QR holds the address and no token.
- [ ] Live, your steps:
  - [x] Tailscale on the PC and `kbos remote tailscale` (2026-10-30, after approving Serve for the tailnet);
    `/api/pocket/pair` gives the tailnet `/pocket` address and no token;
  - [ ] scan the QR on the phone and open `/pocket`;
  - [x] tap a Telegram button (2026-10-30: the `kbos notify test` button was answered).

## Not done (on purpose)
- **Photos through the share sheet:** upload them in Files.
- **iPhone share-sheet entry for the web app:** iOS doesn't offer one; the Capture Shortcut covers it.
