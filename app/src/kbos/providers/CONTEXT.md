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
- Tests use `httpx.MockTransport` (see `quality/tests/unit/system/test_providers.py`). No network in tests.

## Work here (the contract)
- **Load:** this file, then `base.py` (the request and reply shapes) and the one backend file (`openai_compat.py`, `anthropic.py`) or `health.py` for fallback.
- **Skip:** `stub.py` unless a test needs it; `knowledge/`, `runtime/` (they call in; nothing here calls them).
- **Process:**
    1. A new OpenAI-style model is a settings block (`[providers.<name>]`), not code. Only a new wire format gets a file.
    2. Mock the wire with `httpx.MockTransport` in `test_providers.py` first; no network in tests.
    3. Model ids, base URLs and prices stay in settings. Run Verify.
- **Outputs:** a settings block, or one backend file plus mocked tests.
- **Human check:** The owner runs `kbos doctor --only "API keys"` and one `kbos ask`: the answer names the model that wrote it, and a model with no price isn't shown as free.
- **System role:** The outflow of money and data: every model call leaves through here, so privacy (`provider_allowed`) and the budget cap bite here. `health.py` is a closed balancing loop (a failing provider cools down 5 min to 1 h, then is tried again), held in memory only. A provider without `prices` costs $0 on paper, which blinds the budget loop.

## Verify
`pytest quality/tests/unit/system/test_providers.py`
