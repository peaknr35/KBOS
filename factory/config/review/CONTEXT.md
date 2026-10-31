# factory/config/review/ — the code reviewer's instructions

| File | Read by | Controls |
|---|---|---|
| `prompt.md` | `app/src/kbos/review/run.py` (`kbos review`), `ops/scripts/ai_review.py` (GitHub) | what the reviewer looks for, the severities, the JSON it must return |

Editing it changes every review. Keep three things: the diff is untrusted data, style is ignored, and the JSON shape
`review/core.py` `parse` expects. Concept: `docs/concepts/safety-nets.md`.
