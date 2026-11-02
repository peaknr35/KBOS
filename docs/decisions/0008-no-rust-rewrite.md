---
id: 0008
status: accepted
date: 2026-11-01
---
# 0008 — No Rust rewrite

## Context
Companies building AI tools are moving hot paths (tokenizers, storage services) from Python to Rust for speed and
memory safety, and AI agents fix Rust compile errors well. The question came up: should KBOS (about 38k lines of
Python) be rewritten in Rust?

## Decision
No. KBOS stays Python. Rust is used only where it already is: inside dependencies.

- **The time goes to the model, not to Python.** An answer takes seconds while a model writes it; KBOS's own
  Python (search, prompt building, memory) takes milliseconds. OpenAI's reasons (thousands of requests a second)
  don't apply to a single-tenant install.
- **Rust already runs where it matters**, inside dependencies: pydantic-core, cryptography, watchfiles
  (uvicorn[standard]), rpds-py (jsonschema), tiktoken / tokenizers when installed. SQLite and numpy are C.
- **The bugs that matter are logic bugs.** "Lisbon, Berlin and Madrid all current" or "a pasted instruction becomes a
  trusted rule" would compile cleanly in Rust. The borrow checker prevents memory-safety bugs, which Python's runtime
  already prevents.
- **A rewrite would freeze everything else** (pilots, memory fixes) for months.

## Consequences
Revisit only for a measured hot spot, with a ready-made native library rather than hand-written Rust:
- vector search past about 500k passages (`providers/embeddings.py` is brute force) → `sqlite-vec` or `usearch`;
- a one-click customer installer after several paying clients → a packaged runtime (uv standalone, Tauri).
