# REST API

Everything the dashboard does goes through `http://127.0.0.1:8787/api/*`. Send `Authorization: Bearer <KBOS_API_TOKEN>`
(required whenever the token is set in `.env`). The full interactive list is at **http://127.0.0.1:8787/docs**.

## The calls you'll use most
| Do | Call |
|---|---|
| Ask (streams SSE: status, sources, delta, done) | `POST /api/chat` `{"message": "...", "use_web": true}` |
| Search your notes | `GET /api/knowledge/search?q=ledger&limit=8` |
| Add a note | `POST /api/knowledge/notes` `{"title": "...", "text": "..."}` |
| Import a folder on the server | `POST /api/knowledge/ingest-path` `{"path": "..."}` |
| Your projects, newest first | `GET /api/knowledge/projects` |
| Remember | `POST /api/memory` `{"text": "...", "kind": "preference"}` |
| Let KBOS decide what's worth remembering | `POST /api/memory/observe` `{"text": "..."}` |
| Recall | `GET /api/memory/recall?q=report%20format` |
| Today's brief | `GET /api/memory/today` |
| Start research | `POST /api/runs` (see `/docs` for the body) |
| Watch a run live (SSE, resumable) | `GET /api/runs/{id}/events` |
| Background jobs | `GET /api/jobs` |

```bash
curl -H "Authorization: Bearer $KBOS_API_TOKEN" "http://127.0.0.1:8787/api/knowledge/search?q=ledger"
```

## Clients
- **TypeScript / JavaScript**: `app/packages/kbos-memory-js` (`KbosMemory` class + `kbos-memory` CLI).
- **Obsidian**: `app/packages/obsidian-plugin` (ask, send a note, remember a selection, insert today's brief).
- **Python in the same process**: `from kbos.memory import Memory`.
- **OpenAI-style**: [any-openai-client.md](any-openai-client.md).
