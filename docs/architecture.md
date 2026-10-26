# Architecture

## Three layers
```
Application   app/web/ (React)  ·  kbos CLI  ·  WhatsApp webhook  ·  Obsidian plugin
                 │ HTTP + SSE
              app/src/kbos/api  (auth, validation, streaming)  ── calls the same services as the CLI
Execution     app/src/kbos/runtime   worker process: claims tasks, runs the turn loop
                 ├─ context/     compiles a fresh manifest per model call
                 ├─ providers/   OpenAI · Anthropic · Kimi · Gemini · Grok · Ollama
                 └─ tools/       kb_search · web_search · calendar · sandbox · html_artifact · gdocs_export
Data          app/src/kbos/storage  one SQLite file (data/kbos.sqlite) + data/sources, data/runs/<id>/
```

## Components and owners
| Responsibility | Owner module | Not an agent? |
|---|---|---|
| Turn a goal into spec + task graph | `runtime/roles.py::director` | role (model) |
| Gather evidence | `runtime/roles.py::researcher` | role (model) |
| Write report | `runtime/roles.py::writer` | role (model) |
| Check citations/requirements | `runtime/roles.py::verifier` | role (model) |
| Schedule, lease, retry, cancel | `runtime/scheduler.py`, `runtime/worker.py` | service |
| Write memory | `memory/service.py` (the one write gate) | service |
| Import documents | `knowledge/ingest.py` | service |
| Resolve citations / build evidence packets | `knowledge/evidence.py` | service |
| Publish progress | `runtime/events.py` | service |
| Go / no-go decisions (remember? keep passage? citation holds? needs web?) | `judge/` (Jev) | subagent (decision model, not LLM) |

## Dependency rules
- `storage` depends on nothing in KBOS. Everything else may use `storage`.
- `memory`, `knowledge`, `providers` never import `api` or `runtime`.
- `runtime` may use `memory`, `knowledge`, `providers`, `tools`, `context`.
- `api` and `cli` are thin: validate, call services, format output.
- `app/web/` talks only to `/api/*`.

## Request flows
**Grounded chat** — `POST /api/chat` → recall memory packet → search knowledge → compile evidence packet →
(web fallback if weak and allowed) → stream answer with `[S1]` citations → admission policy on the user turn.

**Durable research** — `POST /api/runs` → run `queued` + director task → worker plans spec → (approval) →
researcher tasks (≤2 parallel) → writer → verifier → done | repair once | blocked. Every step emits an event.

**Stateless research** — `POST /api/research/stream` runs the same stage functions in-process and streams
`planning → researching → writing → verifying → final_report`. Used in public mode and Cloud Run.

## Observable execution
Events describe actions ("Searching your notes", "Found conflicting dates", "Waiting for approval").
KBOS never presents them as the model's private reasoning.
