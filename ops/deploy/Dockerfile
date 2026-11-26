# KBOS app image: builds the React dashboard, then runs the Python API (or worker) serving it.
# Build from the repo root:  docker build -f ops/deploy/Dockerfile -t kbos .

# ---- 1. dashboard ----
FROM node:22-alpine AS web
WORKDIR /web
COPY app/web/package*.json ./
RUN npm ci --no-audit --no-fund
COPY app/web/ ./
RUN npm run build

# ---- 2. python app ----
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
RUN useradd --create-home --uid 10001 kbos
COPY pyproject.toml ./
COPY app/src/ ./app/src/
RUN pip install .
COPY factory/config/ ./factory/config/
COPY factory/workflows/ ./factory/workflows/
COPY factory/contracts/ ./factory/contracts/
COPY quality/evals/ ./quality/evals/
# The app serves the dashboard from <KBOS_ROOT>/app/web/dist (WEB_DIST in app/src/kbos/paths.py), i.e. /app/app/web/dist.
COPY --from=web /web/dist ./app/web/dist
RUN mkdir -p /app/data && chown -R kbos /app
USER kbos
ENV KBOS_SERVER__HOST=0.0.0.0 KBOS_SERVER__PORT=8787 KBOS_ROOT=/app
EXPOSE 8787
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request,os;urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\",\"8787\")}/healthz')"
# Cloud Run sets $PORT; locally it is 8787.
CMD ["sh", "-c", "kbos serve --host 0.0.0.0 --port ${PORT:-8787}"]
