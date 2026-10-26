---
id: 0002
status: accepted
date: 2026-10-24
---
# 0002 — Model providers over raw HTTP with two wire formats

## Context
KBOS must talk to OpenAI, Anthropic, Kimi K2 (Moonshot), Gemini, Grok (xAI), and local Ollama/Llama.
Model IDs change monthly. Vendor SDKs add six dependencies and six mocking styles.

## Decision
- Two adapters in `app/src/kbos/providers/`: `openai_compat.py` (OpenAI Chat Completions shape — used by OpenAI,
  Kimi `https://api.moonshot.ai/v1`, Grok `https://api.x.ai/v1`, Gemini `https://generativelanguage.googleapis.com/v1beta/openai/`,
  Ollama `http://ollama:11434/v1`) and `anthropic.py` (Messages API).
- All built on `httpx` with an injectable transport, so tests use `httpx.MockTransport` — no network, no keys.
- Every model ID and base URL lives in `factory/config/settings.toml`, never in code.
- Tool use is done with a JSON action protocol in the prompt (`runtime/turn_loop.py`), so local models work too.

## Consequences
- Provider-specific features (native tool calling, prompt caching) are not used yet. Add per adapter if evals show value.
