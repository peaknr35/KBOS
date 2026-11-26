# app/src/kbos/voice/ — talk to KBOS (M48)

## Purpose
Voice-first, not voice-only: you speak (dashboard mic, a Telegram voice note, or a wake word on this PC), KBOS reads
what you said against the work in flight, does one checked thing, and answers out loud with the details on screen.

## Start here
- `ledger.py` — the versioned task ledger: decide (Jev → local model → rules), check (code enforces), receipts

## File map
| File | Owns |
|---|---|
| `ledger.py` | `task_ledger` reads/writes, `live`, `latest`, `deliverable`, `played` (receipt), `finish` (current version only), `sync` (runs → results), `rules` / `decide` / `check`, `log_turn` |
| `turn.py` | `turn`: one utterance → talk (answer now) · new (a board card in Next, run in the background) · refine (new version; revise or restart the run) · cancel · status · feedback · stop; `speakable` |
| `speech.py` | local speech: `transcribe` (faster-whisper), `synthesize` (Kokoro → WAV), `to_ogg_opus` (ffmpeg, for Telegram), `available` |
| `telegram.py` | `voice_note`: a voice note from your own chat → one turn → text + voice note back (`notify.handle` routes it) |
| `listen.py` | `kbos listen`: openWakeWord on this PC, `Segmenter` (end of a turn), `wav_bytes`, heartbeat |
| `live.py` | the cloud realtime voice (`[voice] engine = "gemini_live"`): `refuse` (privacy, key, budget), `LiveSession` (Live API protocol, only KBOS's `SAY:` plays, metering into `usage`), `Relay` (dashboard ↔ ledger ↔ Google), `hear` (for compare) |
| `compare.py` | `kbos voice compare`: word error rate, time to hear and operation accuracy on your recordings, per engine (`wer`, `engines`, `compare_all`) |

## Inputs → outputs
Audio or text in (`/api/voice/turn`, `WS /api/voice/live`, Telegram, the listener). Writes `task_ledger` and `voice_turns` (migration
`0030_voice.sql`), board cards and runs (through `board.add` + `scheduler`), answers (through `knowledge/answer.py`),
feedback (`memory/episodic/feedback.give`), `activity(type="voice")`, and `activity(type="usage", role="voice")` for cloud voice minutes.

## May depend on / must not
- May use: board, runtime.scheduler, knowledge.answer, memory.episodic.feedback, judge, proactive.collect (local model), notify, storage
- Must not: approve anything (approvals change only from a tap); send audio to a cloud service unless an engine you
  turned on does (gemini_live: privacy not `local`, the key in `.env`, `[budget] daily_usd` with room); let a cloud
  model decide an operation or speak its own words; keep audio unless `[voice] keep_audio`

## Invariants
- A model picks the operation; `check` applies it only to the task's current live version (a stale pick is a no-op).
- A result from a replaced version is dropped (`finish` refuses it) and never spoken (`deliverable` and `played` skip it).
- "Stop" stops speech, never work; "cancel" stops work. Delivery counts only after a playback receipt.
- The cloud voice is only the voice: what it hears goes through `turn()`, and its audio plays only for a `SAY:` KBOS sent,
  checked against the live version; a reply to an utterance you already followed with another is never spoken.
- Speech is optional: without `kbos[voice]` the dashboard speaks with the browser's voice and typed turns still work.

## Work here (the contract)
- **Load:** this file, then `ledger.py` (decide, check, receipts) or `turn.py` (one spoken turn).
- **Skip:** `live.py` (the cloud realtime relay) unless the task is cloud voice; `notify/`.
- **Process:**
    1. Reproduce in the voice tests with text in place of audio.
    2. A model picks the operation; `check` applies it only to the task's current live version (a stale pick does nothing).
    3. Voice never approves anything: approvals change only from a tap. Run Verify.
- **Outputs:** code plus a test.
- **Human check:** The owner says one command and one correction: the first does one checked thing, the second is recorded as their correction.
- **System role:** An input channel that counts as the owner speaking (a spoken correction is high trust). That is why it must never let a model speak its own words as the owner's, or approve by voice.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/runtime/test_voice.py quality/tests/unit/runtime/test_voice_live.py`

## Read next only if needed
- `docs/concepts/voice.md` — what you can say and how to set it up
- `board/CONTEXT.md` — how a spoken task becomes a run
Skip: `app/web/`, `references-private/`
