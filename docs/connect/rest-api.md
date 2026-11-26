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
| Remember (a proposal from your app, see below) | `POST /api/memory` `{"text": "...", "kind": "preference"}` |
| Remember as your own word | `POST /api/memory` `{"text": "...", "as_owner": true}` (owner token only) |
| Let KBOS decide what's worth remembering | `POST /api/memory/observe` `{"text": "..."}` |
| Recall | `GET /api/memory/recall?q=report%20format` |
| Today's brief | `GET /api/memory/today` |
| Start research | `POST /api/runs` (see `/docs` for the body) |
| Watch a run live (SSE, resumable) | `GET /api/runs/{id}/events` |
| Background jobs | `GET /api/jobs` |

```bash
curl -H "Authorization: Bearer $KBOS_API_TOKEN" "http://127.0.0.1:8787/api/knowledge/search?q=ledger"
```

## Who a memory write is from
Only your own word replaces a fact KBOS keeps. A script or plugin holding the token is not you speaking, so a REST
`remember` or `observe` counts as **an app**: name it with an `X-KBOS-Client` header (`obsidian`, `my-script`;
lowercase letters, digits, `.`, `_`, `-`, up to 40), or it is `api`. An app is trusted like another AI tool over MCP:
a new memory can be kept, but replacing a kept fact waits for your yes in the review inbox, and the memory's source
reads "an app (my-script), through the API".

To write as yourself (your phone's "remember this", your own CLI), send `"as_owner": true` in the body. Only the owner
credential may: the `KBOS_API_TOKEN`, your Tailscale login on the phone door, or no token on a 127.0.0.1 laptop.
Anything else gets `403`. The dashboard is you too: it sends `X-KBOS-Client: dashboard` from its own page, and KBOS
takes that as your word only with your token and a same-origin browser request. This is a guard against tools
speaking for you by default, not a lock: anyone holding your owner token can still send `as_owner`.

```bash
curl -H "Authorization: Bearer $KBOS_API_TOKEN" -H "X-KBOS-Client: my-script" -H "Content-Type: application/json"      -d '{"text": "Prefer metric units", "kind": "preference"}' http://127.0.0.1:8787/api/memory
```

## Clients
- **TypeScript / JavaScript**: `app/packages/kbos-memory-js` (`KbosMemory` class + `kbos-memory` CLI). Sends
  `X-KBOS-Client: kbos-memory-js` (set `client` to name your app); `remember(text, kind, pinned, { asOwner: true })`.
- **Obsidian**: `app/packages/obsidian-plugin` (ask, send a note, remember a selection, insert today's brief). Sends
  `X-KBOS-Client: obsidian`: a remembered selection that would replace a kept fact waits for your yes.
- **Python in the same process**: `from kbos.memory import Memory`.
- **OpenAI-style**: [any-openai-client.md](any-openai-client.md).
