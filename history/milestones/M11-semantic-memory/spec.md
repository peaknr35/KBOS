---
id: M11
title: Semantic memory (from an earlier prototype)
status: review
updated: 2026-10-25
---
# M11 — Semantic memory

## Goal
Optional embeddings (any OpenAI-compatible /embeddings: Ollama, OpenAI, Gemini) blended into knowledge search and memory
recall, and semantic synapses during sleep. Off by default; never required.

## Deliverables
- `providers/embeddings.py` (Embedder, nearest, embed_pending Job, estimate, embed_memories, memory_vectors)
- `storage/migrations/0006_memory_embeddings.sql`; `[models] embedding`, `embedding_dim`
- search/recall fusion; `kbos embed [--dry-run]`; sync embeds new passages; sleep embeds new memories

## Acceptance test
`pytest tests/unit/memory/test_semantic.py` — "car service" finds "Automobile upkeep…" only with embeddings; unreachable
embedder falls back to keywords.
