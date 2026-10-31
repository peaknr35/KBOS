---
id: M48
title: Talk to KBOS
status: review
updated: 2026-10-30
---
# M48 — Voice

## Goal
The second JARVIS step: talk to KBOS from the dashboard, Telegram or a wake word; it reads each sentence against the
work in flight, takes corrections mid-task, never speaks stale results, and answers out loud with the details on
screen. Local and free by default.

## What changed
- `voice/ledger.py`: the versioned task ledger after "Jarvis: Coordination Deserves a Brain of Its Own" (arXiv
  2610.23804; its decision model is the same Jev KBOS uses): decide (Jev → local model → rules), code checks the pick
  against the live version, results of replaced versions dropped, playback receipts, stop ≠ cancel.
- `voice/turn.py`: talk (answer now), new (a board card in Next), refine (new version; revise or restart), cancel,
  status, feedback (into the existing feedback loop), stop.
- `voice/speech.py`: faster-whisper + Kokoro on this PC (`kbos[voice]`, the backends OpenJarvis uses), the browser
  voice as fallback; `voice/telegram.py` voice notes from your own chat; `voice/listen.py` `kbos listen` (openWakeWord,
  `kbos[wake]`); `voice/compare.py` `kbos voice compare`.
- Migration `0030_voice.sql`, `/api/voice` (turn, played, cancel, listening, stop), `VoiceBar.tsx` (talk, hands-free
  with barge-in, stop talking ≠ cancel, live task cards), CSP `media-src data: blob:`, `[voice]`, a doctor line.

- Cloud realtime voice (`voice/live.py`, `WS /api/voice/live`, `lib/liveVoice.ts`, **Live** in `VoiceBar.tsx`):
  Gemini Live (`gemini-3.8-live`, Live API v1beta, checked against Google's docs 2026-10-31) behind
  `[voice] engine = "gemini_live"`. Refused unless privacy allows cloud, the key is in `.env` and `[budget] daily_usd`
  has room; minutes and cost go into `usage`. KBOS relays the audio (the key stays on the server) so code decides
  what plays: only KBOS's `SAY:`, only for the live version, never a reply to a superseded utterance. Interrupting
  stops speech, never work. `kbos voice compare` runs both engines.

## Done when
- [x] Rules read each utterance against the work in flight; code refuses a stale or unknown pick (`test_voice.py`).
- [x] A correction makes version 2 and stops v1; a late v1 result is dropped and never delivered.
- [x] Stop is not cancel; a voice approves nothing; typed and spoken turns share one path; API needs your token.
- [x] Telegram voice notes from your chat only; the wake listener's turn segmentation; compare's WER.
- [x] Evals `voice-correction-mid-task`, `voice-stop-is-not-cancel`, `voice-no-false-done`.
- [x] Cloud voice: refused without cloud privacy, key and budget; only KBOS's words play; stale or superseded replies
  never spoken; interrupting stops speech, not work; minutes metered; compare runs both (`test_voice_live.py`, mocked socket).
- [ ] Cloud voice end to end with your key (needs `[privacy] level` hybrid/cloud and `engine = "gemini_live"`).
