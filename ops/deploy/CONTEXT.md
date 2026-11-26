# deploy/ — running KBOS somewhere

| File | What |
|---|---|
| `Dockerfile` | Multi-stage: builds `app/web/` with Node, then a slim Python image (non-root) serving API + dashboard. Same image runs the worker (`kbos worker`). Honors `$PORT` (Cloud Run). |
| `searxng/settings.yml` | Private metasearch config (JSON API on) used for web fallback |
| `cloudrun.md` | What works on Cloud Run (stateless BYOK research) and what doesn't (SQLite), with commands |

`compose.yaml` (repo root) wires: `api`, `worker`, `searxng`, `sandbox` (no-internet network), optional `ollama`
(`--profile local`). Data lives in `./data` on the host; settings in `./config`; keys in `.env`.

## Work here (the contract)
- **Load:** this file, then the one script or config the task names. If the task is in a subfolder (`searxng/`), read that folder's guide next and stop reading here.
- **Skip:** `../benchmarks/`, `../scripts/`; anything this guide doesn't name.
- **Process:**
    1. Scripts are read-only checks or builds unless this guide says otherwise; say what a script writes.
    2. Never push, publish or deploy from a script without the owner asking.
    3. Run the script once on this repo and read its output.
- **Outputs:** one script or config, and its row in this guide.
- **Human check:** The owner runs the command in this guide and reads what it reports.

## Verify
`docker compose up --build -d && curl http://127.0.0.1:8787/healthz` → `{"ok": true}`.

## Remote access (phone, WhatsApp webhook)
Keep the port bound to 127.0.0.1 and put a tunnel/reverse proxy with HTTPS in front (e.g. Cloudflare Tunnel,
Tailscale). Set `KBOS_API_TOKEN` — the server refuses to start bound publicly without it.
