# providers/ — talking to models

## Purpose
One interface (`Provider.complete` / `Provider.stream`) over every model backend (ADR 0002).

## File map
| File | Owns |
|---|---|
| `base.py` | `ChatRequest`, `Completion`, `Chunk`, `ProviderError`, cost calc from settings `prices` |
| `openai_compat.py` | OpenAI Chat Completions shape: OpenAI, Kimi, Grok, Gemini (OpenAI endpoint), Ollama |
| `anthropic.py` | Anthropic Messages API |
| `stub.py` | Offline deterministic provider for tests/evals/demo |
| `registry.py` | `get_provider()` (key resolution per mode, privacy check), `list_providers()` |

## Add a provider
OpenAI-compatible? Only add a `[providers.<name>]` block in `factory/config/settings.toml` (kind = "openai_compat").
New wire format? Add `<name>.py` subclassing `Provider`, register in `registry.KINDS`, add mocked tests.

## Invariants
- Model ids and base URLs live in settings, never in code.
- Public mode: keys only from the request (`byok_key`). Never log a key; errors are truncated vendor messages.
- Tests use `httpx.MockTransport` (see `quality/tests/unit/test_providers.py`). No network in tests.

## Verify
`pytest quality/tests/unit/test_providers.py`
