# .github/ — GitHub automation

| Path | Does |
|---|---|
| `workflows/ci.yml` | on every push and pull request: ruff, pytest (no keys, no network), evals with the offline model, `ops/scripts/check_icm.py`, the secret scan (`ops/scripts/scan_secrets.py`), and the dashboard build |
| `workflows/ai-review.yml` | on pull requests: the AI review (`ops/scripts/ai_review.py`) and the sensitive-path sign-off (`ops/scripts/sensitive_gate.py`). Both fail closed. Rules shared with `kbos review`: `app/src/kbos/review/core.py`, prompt `factory/config/review/prompt.md` |

Run the same checks locally before pushing: `.venv/Scripts/python -m pytest -q`, `python ops/scripts/check_icm.py`,
`python ops/scripts/scan_secrets.py`, `cd app/web && npm run build`, and `kbos review` (or install the hook once:
`kbos review --install-hook`).

## Turning on the AI review (about 15 minutes, once the repo is on GitHub)
1. Settings → Secrets and variables → Actions: variables `REVIEW_BASE_URL` (any OpenAI-compatible `/v1` URL) and
   `REVIEW_MODEL`; secret `REVIEW_API_KEY`.
2. Settings → Rules → a branch ruleset on `main`: require a pull request, require the status checks
   `ai-review / review` and `ai-review / sensitive-gate`, block force-push, no bypass list.
3. Open a test pull request with an f-string SQL query: the review must go red.
4. A pull request that touches a sensitive path needs the 4 checklist lines from `review/core.py` `CHECKLIST`,
   ticked, in its description (GitHub won't let you approve your own pull request, so this stands in for a second
   reviewer).
