# Any OpenAI-style app

KBOS speaks the OpenAI Chat Completions API, so any app or SDK that lets you set a **base URL** can use your second
brain: Open WebUI, LibreChat, chat apps on your phone, LangChain, the official `openai` SDKs.

| Setting | Value |
|---|---|
| Base URL | `http://127.0.0.1:8787/v1` (from another device: your computer's address, with KBOS bound to it) |
| API key | your `KBOS_API_TOKEN` from `.env` |
| Model | `kbos` (your default model), or `kbos/<provider>` such as `kbos/anthropic`, `kbos/openai`, `kbos/ollama` |

`GET /v1/models` lists the models. Streaming works.

```python
from openai import OpenAI
client = OpenAI(base_url="http://127.0.0.1:8787/v1", api_key="<KBOS_API_TOKEN>")
r = client.chat.completions.create(model="kbos", messages=[{"role": "user", "content": "What did we decide about the ledger?"}])
print(r.choices[0].message.content)     # the answer, with [S1]… citations and a Sources list at the end
```

## What happens on each call
Same as the dashboard chat: KBOS recalls relevant memories, searches your notes (and the web if your notes don't
cover it and web search is on), and has the chosen model answer with citations. KBOS uses its own grounded prompt,
so `temperature`, `max_tokens` and your system message are ignored.

## Limits, on purpose
- **Read-only**: calls aren't saved as chats and nothing is remembered from them. Use MCP or the REST API to write.
- Only the **latest user message** is searched; earlier turns aren't.
- Needs the server running (`kbos up`) and personal mode. If KBOS listens beyond your own machine, the token is required.
