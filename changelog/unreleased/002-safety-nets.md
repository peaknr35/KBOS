## Unreleased — Safety nets

- **Mistakes become rules.** When you reject a report, send work back, correct an answer (typed or spoken) or reject
  a claim, KBOS logs it: what it did, what it should have done, and the fix. A mistake seen twice, or one bad one,
  becomes a proposed rule you approve on Today, plus a test case that replays the real input. `kbos failures` lists
  them; `kbos failures add` logs one by hand. The log stays yours and is never shared.
- **Code review before it ships.** `kbos review` has your local model review your changes for what breaks production
  (injection, missing checks, data loss, runaway costs), not style. It blocks on anything critical, on a key in the
  code, and whenever the review couldn't really happen. `kbos review --install-hook` runs it before every push; risky
  files also need your sign-off. The same check is ready for GitHub pull requests, and CI now scans for keys.
- **Client data stays on your machine.** List client projects in `[privacy] client_projects`, and anything from them
  is answered by your local model (or refused if you have none), never a cloud one, unless that client opted in.
  `[budget] hard_daily_usd` moves chat to local too once you've spent enough for the day.
- **Licenses checked.** `kbos doctor` lists the models you use whose license you haven't checked yet
  (`factory/config/policies/model-licenses.csv`).
- **More keys masked, login mail never kept.** AWS, GitHub, Slack, Google, Hugging Face keys, private keys and
  passwords in links are masked; password-reset and login-code emails are skipped.
- For client work: `docs/business/` (what leaves their building, the four buyer questions). Concept:
  `docs/concepts/safety-nets.md`.
- **Fixed: questions your notes answer now search them.** "Who is the office manager?" or "What does a callout
  cost?" used to get a general answer without looking at your notes; now they're searched and cited (general
  questions like "What is photosynthesis?" still get a general answer).
- **Fixed: `kbos ask` never shows a blank screen.** If it can't answer, it says why and what to do (for example
  `ollama pull llama3.2`). A default model with no key falls back to one that works, and a cheap model that's down
  falls back to your main one, never from a local model to a cloud one when client data is involved.

