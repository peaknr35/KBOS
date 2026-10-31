# Performance: where KBOS spends its time, and why it's Python

The rule the AI industry settled on: write the AI work in Python, and run what happens on every request in compiled
code. KBOS already does that. Its hot paths run in compiled engines:

| What | Runs in |
|---|---|
| Full-text search (BM25) | SQLite FTS5, C |
| Vector search | numpy, C |
| Settings and API validation | pydantic-core, Rust |
| Token counts (with `kbos[tokens]`) | tiktoken, Rust |

What stays in Python (chunking, key terms, prompts, orchestration) takes milliseconds per request.

## Measure, don't guess: `kbos bench`

```bash
kbos bench               # Python steps, search (cold and warm), the database drive, vector search
kbos bench --model       # also one cheap model call (costs a call)
kbos bench --compare     # against the previous bench (kept in data/bench/)
```

It prints one verdict per part. It recommends compiled code only where Python is at least 30% of a request's time.
A typical result on a large library kept on a USB drive:

- Python steps per request ≈ 0.6 ms: not the bottleneck.
- Cold search up to 28 s, warm 1.3 ms: the difference is the drive, not the code.
- 10 ms per random read on the USB drive: move `data/` to an SSD for the biggest speed-up.

## Real token counts

KBOS estimates tokens as characters ÷ 4 until the tokenizer is available. For exact counts in the context ledger,
Context Lab and the usage numbers:

```bash
pip install "kbos[tokens]"
kbos tokens fetch        # once: a 4 MB encoding file, no data sent. Under privacy "local" add --yes.
kbos tokens              # status
```

Counting never downloads anything by itself. The counts are OpenAI's tokenizer (`o200k_base`): exact for OpenAI
models, close for Claude, Kimi and Gemini. A provider's reported usage stays the authority wherever it exists.
Evidence budgets stay character-based on purpose, so retrieval doesn't shift.

## The compiler gate for agent-written code

Rust's best trick for AI agents is that its compiler refuses broken code and says which line broke which rule, so
the agent can fix it before it ships. KBOS applies the same idea to every code file a worker writes in a task:

- **Python** is compiled, then checked with ruff's error-only rules (syntax, undefined names).
- **JavaScript** goes through `node --check`.
- **JSON, YAML and TOML** are parsed.

Errors go back to the worker with the file and line, at most twice. If the code still doesn't build, the run shows
"Code still doesn't build: …" instead of hiding it.

Only checks that write nothing run by themselves. Builds such as `cargo check`, `tsc` or a project's tests write build
folders, so they stay `shell_run` commands that wait for your approval.
