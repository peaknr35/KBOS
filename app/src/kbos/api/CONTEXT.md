# api/ — HTTP + SSE (thin layer)

## Purpose
Validate requests (Pydantic), authenticate (`auth.py`), call services, stream events. No business logic here.

## File map
| File | Routes |
|---|---|
| `app.py` | `create_app()`; trusted-host check in personal mode (`[server] allowed_hosts`; the WhatsApp webhook is exempt); provider-error mapping; JSON bodies over 8 MB refused with 413 (`_body_limit`; multipart uploads are capped per route); `/mcp` (Claude bridge, personal mode, `kbos.mcp`; on the tailnet door only the owner's Tailscale login, as `/api`); mounts `app/web/dist` with SPA fallback |
| `auth.py` | `caller` dependency (personal bearer token, never in a URL: signed links `sign_link`/`verify_link` for one path, once, 10 min / public BYOK headers), `personal_only`, startup refusal (exposed host or a tunnel domain in `allowed_hosts` without a token), `board_person` (board routes only), `is_owner` (the owner's own credential, not a signed link: gates `as_owner` memory writes) |
| `sse.py` | `sse()` formatter, `stream()` response |
| `snapshot.py` | `Snapshot`: `/api/brain` + `/api/knowledge` counts stay exact while fast; once slow (big library, busy disk) the last one is served at once and refreshed in the background (`data/cache/<name>.json`) |
| `routes_connectors.py` | `/api/connectors` (list, add, test, tools, enable, remove, sync, import preview/apply, `POST /api/connectors/notebooklm` preset), `/api/computer` (profile, scan, suggest, access); owner only |
| `routes_teams.py` | `/api/teams` list, `POST /api/teams/{key}/run`, `PUT /api/teams/{key}/schedule`, `GET|PUT /api/teams/{key}/station` (Station view, M28); `/api/version` (update check only when `[updates] check`), `/api/changelog` + `/seen` (What's new) |
| `routes_feedback.py` | `POST /api/answers/{id}/feedback` (👍 / 👎 / a correction → episode, outcome learning, attribution), `/api/episodes`, `/api/episodes/stats` (M29) |
| `routes_vocab.py` | `/api/vocab/terms` (list, add, PATCH approve / retire / fix), `/api/vocab/review`, `/api/vocab/documents/{id}`, `/api/vocab/types` (M31) |
| `routes_pocket.py` | the phone (M33): `GET /api/pocket/pair` (tailnet address + QR SVG, never a token), `POST /api/pocket/capture`, `POST /pocket/share` (the PWA share target) |
| `routes_contextlab.py` | Context Lab (M34): `/api/contextlab/suites`, `/preview` (the submitted inputs, no model call), `/runs` (start in the background, list, detail, a trial, CSV / HTML export) |
| `routes_learning.py` | the learning loop's review queues (M37–M38): `/api/learning/skills` (+ approve / retire), `/owner-model` (+ decide), `/work`, `/rubrics` |
| `routes_brain.py` (M40–M41 additions) | `/api/brain?brain=<id>` (one folder's brain), `/api/brains` (child brains, breadcrumbs), `/api/brains/senses`, `/learning`, `/nerves`, `POST /api/brains/think`, `/api/activity?brain=`, `/api/brain/item?brain=` |
| `routes_loops.py` | `/api/loops` start/list/one, `/api/loop/models`; `/api/lessons` (list, add, status), `POST /api/runs/{id}/keep` (keep feedback as a lesson); `/api/daily-log`; `/api/spend` |
| `remote.py` | The phone door (M27): on the `[remote] port` listener only, your Tailscale login + tailnet host count as you (`tailnet_owner`); used by `auth.caller`, `board_person` and the host check |
| `routes_council.py` | `/api/council` convene, list, detail (verdict, rounds, the Chair's question), `ask` one seat, seats + roster; `/api/specialists` catalog + star |
| `routes_board.py` | `/api/board` cards, move, labels, assign, comments, share text, `context`, `from-insight`, people + board tokens (teammates see only their cards); auth `board_person` (owner token or a board-only person token) |
| `routes_system.py` | `/healthz`, `/readyz`, `/metrics` (owner only, Prometheus text), `/api/config`, `POST /api/link` (a signed link for an iframe or download) |
| `ratelimit.py` | token bucket per caller (the owner token, else the client IP: a made-up token never buys a fresh bucket) (`[server] rate_per_min`, `heavy_per_min` for model-backed routes); 429 + `Retry-After`; health checks exempt |
| `routes_chat.py` | `POST /api/chat` (SSE), `/api/conversations`, `/api/messages/{id}` (where a source links), `/api/answers/{id}/provenance` (M60) |
| `routes_knowledge.py` | `/api/knowledge` list, search, notes, upload, ingest-path, delete |
| `routes_grants.py` | `/api/grants`: access that ends, for one job (M65) |
| `routes_privacy.py` | `/api/privacy/statement`, `/api/privacy/erase` (preview, then erase with its token), `DELETE /api/conversations/{id}` (M65) |
| `routes_standing.py` | `/api/standing` list/add, `/api/standing/{id}/refresh` and `/approve` (M66; only you approve) |
| `routes_capsules.py` | `/api/capsules` list/save, `/{id}` (with history, paste and CTP), `/{id}/revoke`, `/share`, `/promote`; `/api/capsules/shared/{token}` is the one route whose key is the share token (M68) |
| `routes_phone.py` | `/api/phone`: status, access level, capture, sync, outbox (M63) |
| `routes_memory.py` | `/api/memory` CRUD, recall, today, approve/correct/resolve; M60: `/{id}/why`, `/{id}/edit`, `/{id}/reject`, `/{id}/confirm`, `/still-true`, `/health`, `/export`. `writer()`: `remember`/`observe` are `("app", X-KBOS-Client or "api")` (medium trust, replacements wait) unless the dashboard (owner credential + `X-KBOS-Client: dashboard` + same-origin) or `as_owner=true` (owner credential only, else 403) |
| `routes_runs.py` | `/api/runs` create/list/get, events SSE with replay, answers, cancel, artifacts |
| `routes_research.py` | `POST /api/research/stream` stateless deep research (public mode / Cloud Run) |
| `routes_compare.py` | `POST /api/compare` same prompt across models (SSE) |
| `routes_tools.py` | calendar, sandbox run, artifacts, Google Docs export, personas |
| `routes_integrations.py` | WhatsApp webhook |
| `routes_evals.py` | eval runs + results |
| `routes_files.py` | `/api/files` Telegram storage: status + list, upload, download, `POST /api/files/backup` |
| `routes_gateway.py` | `POST /api/tool-gateway/call` (M51): agent scripts in the sandbox call tools; a one-time script token, not the API token (host-exempt, listed public in the probe) |
| `routes_nudges.py` | `/api/nudges` (M47): what KBOS said on its own; `POST /{id}` do / done / later / less / always; `POST /run` one pass |
| `routes_voice.py` | `/api/voice` (M48): `POST /turn` (audio or text → one checked turn + WAV reply), `/played` (receipt), `/cancel`, `/listening`, `/stop` |
| `routes_proof.py` | `/api/answers` (approved answers: list, add, from a chat answer, approve, retire) and `/api/timings` (time saved: start, add, stop, report), M57 |
| `routes_troubleshoot.py` | `/api/playbooks` (list) and `/api/playbooks/{id}/assess` (readings → ruled out, next check or cause), M58 |
| `routes_voice_live.py` | `WS /api/voice/live` (M48): the cloud realtime voice relay (token in the first message, same-origin only) → `voice/live.py` |
| `routes_openai.py` | `/v1/models`, `/v1/chat/completions` (OpenAI-compatible, streaming): grounded answers + sources for any OpenAI-style app; token-protected, read-only, personal mode only |

## Invariants
- Every persisting route depends on `personal_only`; public mode exposes only stateless routes (ADR 0003).
- `X-Provider-Key` is passed through to the provider call and dropped — never logged or stored.
- SSE event names match the `type` field of the event dicts produced by services.

## Work here (the contract)
- **Load:** this file, then only the one `routes_*.py`.
- **Skip:** the other route files; `app/web/` (unless the response shape changes).
- **Process:**
    1. Keep the route thin: validate, authenticate, call the service.
    2. A memory or correction write from a non-owner goes through `routes_memory.writer()`.
    3. Run Verify.
- **Outputs:** one route file plus a test; update the table here.
- **Human check:** The owner checks that a script holding the token can't do anything only the owner should do (approve, replace a fact, erase).
- **System role:** The door for the dashboard, phone and scripts. The rate-limit buckets are its only stock. `writer()` decides whose word a REST write counts as.

## Verify
`pytest quality/tests/unit/system/test_auth.py quality/tests/integration`
