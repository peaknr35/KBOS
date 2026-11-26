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
| Judge KBOS for Lyceum Demo Day (the five-minute tour) | `demo-day/README.md` |
| Import files, search, cited answers, projects | `app/src/kbos/knowledge/CONTEXT.md` |
| Memory: remember, recall, today, trust, claims, episodes, feedback | `app/src/kbos/memory/CONTEXT.md` + `factory/workflows/memory-loop/` (the loop, stage by stage) |
| How KBOS learns, when training is allowed | `docs/concepts/learning.md` |
| Sleep, insights, neuromodulators | `app/src/kbos/memory/loop/CONTEXT.md` (sleep), `app/src/kbos/neuro/CONTEXT.md` (gauges) |
| LLM wiki | `app/src/kbos/wiki/CONTEXT.md` |
| Research runs, crew, turn loop | `app/src/kbos/runtime/CONTEXT.md` + `factory/workflows/deep-research/CONTEXT.md` |
| Add a model provider | `app/src/kbos/providers/CONTEXT.md` |
| Add a tool, plugin or integration | `app/src/kbos/tools/CONTEXT.md`, `app/plugins/CONTEXT.md`, `app/src/kbos/integrations/CONTEXT.md` |
| Claude / MCP bridge | `app/src/kbos/mcp/CONTEXT.md` |
| Background jobs, sync | `app/src/kbos/CONTEXT.md` (`jobs.py`), `docs/operations/sync.md` |
| Telegram file storage | `app/src/kbos/storage_remote/CONTEXT.md` |
| Agent personas | `factory/config/agents/CONTEXT.md` |
| Teams (saved swarms), schedules | `app/src/kbos/runtime/CONTEXT.md` (`teams.py`) + `factory/config/teams/CONTEXT.md` |
| Record a change for users | add one file (NNN-slug.md) to `changelog/unreleased/`, then `python ops/scripts/build_changelog.py` (`changelog/CONTEXT.md`) |
| Release a version, update an install | `changelog/` + `VERSION` (bump both), `docs/operations/updating.md`, `UPDATE-WITH-AI.md` |
| Phone access, alerts on Telegram | `docs/connect/phone.md`, `app/src/kbos/api/remote.py`, `app/src/kbos/notify/CONTEXT.md` |
| NotebookLM connector, Station view | `app/src/kbos/connectors/CONTEXT.md` (`notebooklm.py`), `docs/connect/notebooklm.md`, `app/src/kbos/runtime/CONTEXT.md` (`teams.py`) |
| Quality loop, saved lessons, daily log | `app/src/kbos/runtime/CONTEXT.md` (`loop.py`), `app/src/kbos/memory/procedural/CONTEXT.md`, `app/src/kbos/memory/reports/CONTEXT.md` |
| Dashboard screen | `app/web/CONTEXT.md` |
| Tests and evals | `quality/CONTEXT.md` |
| Deploy, scripts | `ops/CONTEXT.md` |

## Status
Read `status:` in `history/milestones/M*/spec.md` frontmatter. That is the only status record.
