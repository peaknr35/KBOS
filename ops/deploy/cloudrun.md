# Cloud Run — what works, what doesn't

**Cloud Run's writable filesystem is in-memory and per-instance.** A SQLite file there disappears when the instance
stops and isn't shared between instances. So:

| Use | On Cloud Run? |
|---|---|
| Public BYOK deep-research API (`/healthz`, `/api/research/stream`, `/api/chat`, `/api/compare`) | ✅ Yes — `KBOS_MODE=public` stores nothing |
| Your personal second brain (memory, knowledge, durable runs, workers) | ❌ Not with SQLite. Run it on your own machine or one persistent VM |

## Deploy the stateless research API
```bash
gcloud run deploy kbos-research \
  --source . \
  --region us-central1 \
  --allow-unauthenticated \
  --set-env-vars KBOS_SERVER__MODE=public,KBOS_SERVER__HOST=0.0.0.0,KBOS_WEB_SEARCH__BACKEND=tavily \
  --set-secrets TAVILY_API_KEY=tavily-key:latest
```
(Cloud Run builds `ops/deploy/Dockerfile` when you point `--source` at the repo with a root `Dockerfile` symlink, or build
and push the image yourself: `docker build -f ops/deploy/Dockerfile -t REGION-docker.pkg.dev/PROJECT/kbos/kbos . && docker push …`,
then `gcloud run deploy --image …`.) The container listens on `$PORT`.

Users send `X-Provider: openai` + `X-Provider-Key: sk-…` with each request (the dashboard's Settings → API keys does this).
Keys are never logged or stored. Rate-limit at a proxy if the URL is public — callers pay with their own keys, but
web search uses yours.

## If you later want the full system in the cloud
Move durable state to a managed database (Cloud SQL Postgres) and artifacts to object storage (GCS), and run the
worker as a separate always-on service. That is a storage-layer change (`app/src/kbos/storage`), not a Docker change.
Record it as an ADR first.
