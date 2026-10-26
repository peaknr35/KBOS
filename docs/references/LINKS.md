# Outside docs KBOS relies on

Links, not copies: vendor pages change, so read the live version.

| Topic | Link | Used by |
|---|---|---|
| Claude model pricing | https://platform.claude.com/docs/en/about-claude/pricing | `[pricing]` in `factory/config/settings.example.toml` (cost tracking) |
| SQLite FTS5 (full-text search, bm25) | https://www.sqlite.org/fts5.html | `app/src/kbos/knowledge/search.py`, `storage/migrations/` |
| Model Context Protocol | https://modelcontextprotocol.io | `kbos mcp` bridge (`docs/claude-bridge.md`) |
| TypeSafe / Jev (calibrated yes/no judge) | https://typesafe.ai | `app/src/kbos/judge/` ([ADR 0004](../decisions/0004-jev-judge-subagent.md)) |
| Interpretable Context Methodology (ICM) | https://arxiv.org/abs/2603.16021 | The whole folder layout: every folder's `CONTEXT.md` |
| LLM Wiki pattern (Karpathy) | https://gist.github.com/karpathy | `kbos wiki` (`app/src/kbos/wiki/`) |
| Reciprocal Rank Fusion (Cormack et al. 2009) | https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf | Hybrid search fusion, k=60 |
