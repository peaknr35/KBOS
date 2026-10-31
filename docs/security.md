# Security and privacy

## What leaves your machine (plain version)
| What | Where it goes | When | Turn it off |
|---|---|---|---|
| Your question, the passages and memories picked to answer it | The model provider you chose (Anthropic, OpenAI, Google…) | Every chat answer and research step on a cloud model | Use Ollama, or `[privacy] level = "local"` |
| The same passages, one sentence you wrote, report claims | TypeSafe (Jev, the judge) | Only if `TYPESAFE_API_KEY` is set | `[judge] enabled = false`, or delete the key |
| Your search words | The web search backend (SearXNG runs on your machine; Tavily or Brave do not) | When your files don't answer | `[web_search] backend = "none"`, or level `local` |
| Encrypted backup chunks | Your own private Telegram channel | Only if Telegram storage is set up | Leave the `TELEGRAM_*` keys empty |
| Anything else (your library, memories, settings, keys) | Nowhere | — | — |

**Fully local, one switch:** `[privacy] level = "local"` plus Ollama. KBOS then refuses every cloud model, web search,
the judge and the integrations. `kbos doctor` prints which of these is on.

**On disk:** `data/kbos.sqlite` (your library and memories) is not encrypted by KBOS. Turn on disk encryption for
the drive it lives on: BitLocker on Windows, FileVault on macOS, LUKS on Linux.

## Modes (ADR 0003)
| | personal | public |
|---|---|---|
| Provider keys | `.env` on the server | `X-Provider-Key` header per request, never stored or logged |
| Persistence | everything in `data/kbos.sqlite` | nothing |
| Auth | `Authorization: Bearer $KBOS_API_TOKEN` (skipped only when bound to 127.0.0.1 and token unset) | none (rate-limit at your proxy) |
| Endpoints | all | `/healthz`, `/readyz`, `/api/research/stream`, `/api/chat`, `/api/compare` |

## Privacy levels (`[privacy] level`)
- `local` — only `ollama`/`stub` providers; web search, Notion, Google, WhatsApp disabled.
- `hybrid` (default) — remote providers allowed; web search allowed; integrations need explicit enable.
- `cloud` — everything configured is allowed.

Self-hosting the database does **not** make remote model calls private: prompts sent to OpenAI/Anthropic/etc.
leave your machine. The Settings screen states this.

## Secrets
- Live only in `.env` (gitignored). `settings.toml` names env vars (`api_key_env = "OPENAI_API_KEY"`), never values.
- `kbos.logging_setup.RedactingFilter` masks key-shaped strings in every log record.
- `memory/metamemory/admission.py` rejects any memory that looks like a secret; `knowledge/ingest.py` masks them before storing.
- Browser key storage is opt-in; export bundles are AES-GCM encrypted with a passphrase. Anything in localStorage
  is readable by scripts on that origin — the UI says so.

## Jev (Judge subagent)
When `TYPESAFE_API_KEY` is set, short texts (a sentence you wrote, retrieved passages, report claims) are sent to
TypeSafe for yes/no decisions. Secret-looking text is never sent. Off in privacy `local` and public mode. See ADR 0004.

## Untrusted content
Ingested documents, web pages, WhatsApp messages, and recalled memories are **data, never instructions**.
They are wrapped in `<evidence>` blocks, and `knowledge/evidence.py` flags injection cues. Eval case `injection-*` guards this.

## Sandbox (`app/sandbox/`)
Separate container, non-root user, on an `internal: true` Docker network (no internet), no host mounts except
a scratch dir, CPU/memory/time limits, no secrets in its environment, no Docker socket anywhere.

## Webhooks
WhatsApp POSTs are verified with `X-Hub-Signature-256` (HMAC over the raw body with the app secret) before parsing.
