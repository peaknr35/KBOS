# Convenience targets. On Windows use the commands directly (or Git Bash + make).
PY ?= .venv/bin/python

.PHONY: setup dev api worker web test build up down eval

setup:            ## create venv, install backend + dashboard deps
	python -m venv .venv && $(PY) -m pip install -e ".[dev]" && cd app/web && npm install

api:              ## API + dashboard on :8787
	$(PY) -m kbos serve --reload

worker:           ## background worker
	$(PY) -m kbos worker

web:              ## dashboard dev server on :5173 (proxies /api to :8787)
	cd app/web && npm run dev

test:
	$(PY) -m pytest -q

build:
	cd app/web && npm run build

up:
	docker compose up --build -d

down:
	docker compose down

eval:
	$(PY) -m kbos eval run
