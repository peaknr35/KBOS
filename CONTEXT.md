# KBOS — task router

KBOS is three things kept apart:
1. **Product**: chat, research, knowledge, memory, wiki, dashboard (`app/src/kbos/api`, `app/web/`).
2. **Execution engine**: director, crew, turn loop, tools, approvals, recovery (`app/src/kbos/runtime`, `app/src/kbos/tools`).
3. **Development method**: ICM. Every folder says what it owns in its `CONTEXT.md`; `factory/` holds the rules,
   `data/` holds the product of each run.

ICM files *describe* the work; Python *enforces* it (stage order, tool permissions, schemas, budgets).

## How a request flows
```
dashboard / CLI / MCP (Claude, Cursor…) / OpenAI-style apps / WhatsApp / Obsidian
  → app/src/kbos/api       (auth, validation, SSE)        app/src/kbos/mcp (stdio bridge)
  → SQLite                 (runs, tasks, events, memories: the source of truth, data/kbos.sqlite)
  → app/src/kbos/runtime   (worker claims a task, turn loop)
      → context/           (compile a fresh, bounded context manifest)
      → providers/         (Anthropic, OpenAI, Kimi, Gemini, Grok, Ollama, stub)
      → tools/             (kb search, web, calendar, sandbox, html, actions, app/plugins/)
  → events → dashboard (the living brain)
```

## Pick a task
| Task | Start at |
|---|---|
| Import files, search, cited answers, projects | `app/src/kbos/knowledge/CONTEXT.md` |
| Memory: remember, recall, today, trust, claims | `app/src/kbos/memory/CONTEXT.md` |
| Sleep, insights, neuromodulators | `app/src/kbos/neuro/CONTEXT.md` |
| LLM wiki | `app/src/kbos/wiki/CONTEXT.md` |
| Research runs, crew, turn loop | `app/src/kbos/runtime/CONTEXT.md` + `factory/workflows/deep-research/CONTEXT.md` |
| Add a model provider | `app/src/kbos/providers/CONTEXT.md` |
| Add a tool, plugin or integration | `app/src/kbos/tools/CONTEXT.md`, `app/plugins/CONTEXT.md`, `app/src/kbos/integrations/CONTEXT.md` |
| Claude / MCP bridge | `app/src/kbos/mcp/CONTEXT.md` |
| Background jobs, sync | `app/src/kbos/CONTEXT.md` (`jobs.py`), `docs/operations/sync.md` |
| Telegram file storage | `app/src/kbos/storage_remote/CONTEXT.md` |
| Agent personas | `factory/config/agents/CONTEXT.md` |
| Dashboard screen | `app/web/CONTEXT.md` |
| Tests and evals | `quality/CONTEXT.md` |
| Deploy, scripts | `ops/CONTEXT.md` |

## Status
Read `status:` in `history/milestones/M*/spec.md` frontmatter. That is the only status record.
