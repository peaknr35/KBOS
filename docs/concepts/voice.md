# Talk to KBOS

> **Add-on, off by default, frozen until 2027-01-30** (KBOS Slim Core, M68). Turn it on with `[features] addons = ["voice"]`: [add-ons.md](add-ons.md).

Speak to KBOS and it answers out loud. What it heard, what it's doing and its sources stay on screen. Voice-first,
not voice-only.

## Three ways to talk
| Where | How |
|---|---|
| **Dashboard** | **Talk** on the home screen (tap again to send), or **Hands-free**: it starts when you speak and sends when you pause. Talking over it stops its voice. |
| **Telegram** | Send your KBOS bot a voice note from your own chat. It answers in text, and as a voice note when local speech and ffmpeg are installed. |
| **Wake word** | `kbos listen` on your PC. It listens only for the wake phrase, then for one turn. Nothing goes to disk, and the dashboard shows when it's listening. |

## What you can say
- **A question** ("what did we decide about the database?"): answered now, from your notes when they matter.
- **Work** ("research the best CRM for a small bakery"): it becomes a board card that agents work in the
  background. You can keep talking.
- **A correction** ("actually only free ones", "don't change any files"): the task gets a new version. The old
  version is stopped, and its result is never used or spoken.
- **"How's it going?"**: the real state of each task. It never claims "done" before it is.
- **"Cancel that"**: stops the work. **"Stop"**: stops its voice only; the work goes on.
- **"That's wrong, it's …" / "good"**: feedback on the last answer, into the same learning loop as 👍/👎.

A voice never approves anything. Paid steps and anything that acts outside KBOS still wait for your tap.

## How it decides
The task ledger follows the "Jarvis: Coordination Deserves a Brain of Its Own" paper (arXiv 2610.23804):
- Each utterance is read against the work in flight. Jev picks the operation when it's allowed, otherwise a local
  model, otherwise rules.
- Code then checks the pick against the task's current version. An operation aimed at a replaced version does nothing.
- An answer counts as delivered only after it has played in full (the playback receipt).

## Setup
- **Local speech, free and private:** `pip install "kbos[voice]"`, then restart KBOS. faster-whisper hears you and
  Kokoro speaks, both on this PC. Without it, the dashboard speaks with your browser's voice and typed turns work.
- **Wake word:** `pip install "kbos[wake]"`, then `kbos listen`. The wake-word models are downloaded once from
  openWakeWord's GitHub. Pick your own phrase with `[voice] wake_phrase` or `--phrase`; a public product should use an
  original name.
- **Measure it:** put recordings plus a same-name `.txt` of what you said (and optionally an `.op` file) in a folder,
  then run `kbos voice compare <folder>`. It reports word error rate, time to hear, and whether it picked the right
  operation.
- `kbos voice` shows what's installed and in flight; `kbos doctor` has a voice line.

## Cloud realtime voice (optional)
With Gemini Live, KBOS hears you while you're still talking and you can talk over it to stop it. Turn it on with
`[voice] engine = "gemini_live"`. It runs only when all three allow it:
- `[privacy] level` is `hybrid` or `cloud` (your voice goes to Google);
- your key is in `.env` (`GEMINI_API_KEY`, or the name in `[voice] live_key_env`);
- `[budget] daily_usd` is set and has room. About $0.005 a minute while it hears you and $0.018 while it speaks
  (Gemini 3.8 Live, Google's paid tier). Each session's minutes and cost go into the same daily cap as everything
  else, and a session ends before it could overspend (`[voice] live_max_minutes`, 10 by default).

Then the dashboard shows **Live**. It is only the voice:
- every sentence goes through the same task ledger as a typed one, so a voice still never approves anything;
- the model never answers on its own: only the words KBOS hands it are played;
- a reply from a replaced version, or to something you already followed with another sentence, is never spoken, and
  speech stops mid-sentence if its task is corrected meanwhile;
- talking over it, "stop" or **Stop talking** stops its voice; only "cancel" stops the work.

Your microphone streams to KBOS, and KBOS relays it to Google with your key, which never reaches the browser.
`kbos voice compare <folder>` measures both engines on your own recordings (`--engine local` or `gemini_live` for one).
