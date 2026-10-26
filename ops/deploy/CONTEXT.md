# deploy/ — running KBOS somewhere

| File | What |
|---|---|
| `Dockerfile` | Multi-stage: builds `app/web/` with Node, then a slim Python image (non-root) serving API + dashboard. Same image runs the worker (`kbos worker`). Honors `$PORT` (Cloud Run). |
| `searxng/settings.yml` | Private metasearch config (JSON API on) used for web fallback |
| `cloudrun.md` | What works on Cloud Run (stateless BYOK research) and what doesn't (SQLite), with commands |

`compose.yaml` (repo root) wires: `api`, `worker`, `searxng`, `sandbox` (no-internet network), optional `ollama`
(`--profile local`). Data lives in `./data` on the host; settings in `./config`; keys in `.env`.

## Verify
`docker compose up --build -d && curl http://127.0.0.1:8787/healthz` → `{"ok": true}`.

## Remote access (phone, WhatsApp webhook)
Keep the port bound to 127.0.0.1 and put a tunnel/reverse proxy with HTTPS in front (e.g. Cloudflare Tunnel,
Tailscale). Set `KBOS_API_TOKEN` — the server refuses to start bound publicly without it.
