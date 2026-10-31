# providers/ — talking to models

## Purpose
One interface (`Provider.complete` / `Provider.stream`) over every model backend (ADR 0002).

## File map
| File | Owns |
|---|---|
| `base.py` | `ChatRequest` (+ `cache_prefix`, the stable start of `system`, M50), `Completion` (+ `tokens_cached`, `tokens_cache_write`, `saved_usd`), `Chunk`, `ProviderError`, `cost()` from settings `prices` = [in, out, cached?, cache write?] and `done()` (one way to build a Completion); Anthropic caches the stable block (`cache_control`), OpenAI-compatible reports `cached_tokens` |
| `openai_compat.py` | OpenAI Chat Completions shape: OpenAI, Kimi, Grok, Gemini (OpenAI endpoint), Ollama |
| `anthropic.py` | Anthropic Messages API |
| `stub.py` | Offline deterministic provider for tests/evals/demo |
| `registry.py` | `get_provider()` (key resolution per mode, privacy check), `list_providers()` |
| `health.py` | fallback: `classify` a ProviderError (quota / missing model / unreachable / auth / transient), cooldowns, `fallback_order` (`[models] fallback`), `pick`; used by task execution and chat |

## Add a provider
OpenAI-compatible? Only add a `[providers.<name>]` block in `factory/config/settings.toml` (kind = "openai_compat").
New wire format? Add `<name>.py` subclassing `Provider`, register in `registry.KINDS`, add mocked tests.

## Invariants
- Model ids and base URLs live in settings, never in code.
- Public mode: keys only from the request (`byok_key`). Never log a key; errors are truncated vendor messages.
- Tests use `httpx.MockTransport` (see `quality/tests/unit/test_providers.py`). No network in tests.

## Verify
`pytest quality/tests/unit/test_providers.py`
