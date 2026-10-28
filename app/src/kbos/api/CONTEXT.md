# api/ — HTTP + SSE (thin layer)

## Purpose
Validate requests (Pydantic), authenticate (`auth.py`), call services, stream events. No business logic here.

## File map
| File | Routes |
|---|---|
| `app.py` | `create_app()`; trusted-host check in personal mode (`[server] allowed_hosts`; the WhatsApp webhook is exempt); provider-error mapping; `/mcp` (Claude bridge, personal mode, `kbos.mcp`); mounts `app/web/dist` with SPA fallback |
| `auth.py` | `caller` dependency (personal bearer token / public BYOK headers), `personal_only`, startup refusal (exposed host or a tunnel domain in `allowed_hosts` without a token), `board_person` (board routes only) |
| `sse.py` | `sse()` formatter, `stream()` response |
| `snapshot.py` | `Snapshot`: `/api/brain` + `/api/knowledge` counts stay exact while fast; once slow (big library, busy disk) the last one is served at once and refreshed in the background (`data/cache/<name>.json`) |
| `routes_connectors.py` | `/api/connectors` (list, add, test, tools, enable, remove, sync, import preview/apply), `/api/computer` (profile, scan, suggest, access); owner only |
| `routes_board.py` | `/api/board` cards, move, labels, assign, comments, share text, `context`, `from-insight`, people + board tokens (teammates see only their cards); auth `board_person` (owner token or a board-only person token) |
| `routes_system.py` | `/healthz`, `/readyz`, `/api/config` |
| `routes_chat.py` | `POST /api/chat` (SSE), `/api/conversations` |
| `routes_knowledge.py` | `/api/knowledge` list, search, notes, upload, ingest-path, delete |
| `routes_memory.py` | `/api/memory` CRUD, recall, today, approve/correct/resolve |
| `routes_runs.py` | `/api/runs` create/list/get, events SSE with replay, answers, cancel, artifacts |
| `routes_research.py` | `POST /api/research/stream` stateless deep research (public mode / Cloud Run) |
| `routes_compare.py` | `POST /api/compare` same prompt across models (SSE) |
| `routes_tools.py` | calendar, sandbox run, artifacts, Google Docs export, personas |
| `routes_integrations.py` | WhatsApp webhook |
| `routes_evals.py` | eval runs + results |
| `routes_files.py` | `/api/files` Telegram storage: status + list, upload, download, `POST /api/files/backup` |
| `routes_openai.py` | `/v1/models`, `/v1/chat/completions` (OpenAI-compatible, streaming): grounded answers + sources for any OpenAI-style app; token-protected, read-only, personal mode only |

## Invariants
- Every persisting route depends on `personal_only`; public mode exposes only stateless routes (ADR 0003).
- `X-Provider-Key` is passed through to the provider call and dropped — never logged or stored.
- SSE event names match the `type` field of the event dicts produced by services.

## Verify
`pytest quality/tests/unit/test_auth.py quality/tests/integration`
