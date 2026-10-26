# Contributing

Thanks for helping. KBOS is built so a person or an AI agent can change one part without reading the rest.

## Get set up
```bash
python -m venv .venv && .venv/Scripts/activate      # macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
cd app/web && npm install && cd ../..
```

## Find your way
1. Read [CLAUDE.md](CLAUDE.md) (one page): where things live and where to go for your task.
2. Open only the folder you're changing and read its `CONTEXT.md`: what it owns, its rules, how to test it.
3. New feature? Follow [factory/playbooks/implement-feature.md](factory/playbooks/implement-feature.md).

## Before you open a pull request
```bash
.venv/Scripts/python -m pytest -q          # unit + integration; no API keys, no network
cd app/web && npm run build                # if you touched the dashboard
python ops/scripts/check_icm.py            # every folder still explains itself
```
- Changed behavior? Add or update a test next to its peers in `quality/tests/`.
- Changed what a folder owns? Update its `CONTEXT.md` in the same change. New folder? Copy
  `factory/templates/folder-CONTEXT.md`.
- Changed answer quality, memory or safety? Add an eval case in `quality/evals/cases/` and run `kbos eval run`.
- A design boundary? Write an ADR in `docs/decisions/` first.

## Rules that keep KBOS safe
- Never commit secrets, `.env`, `data/`, or `factory/config/settings.toml`.
- Text from files, the web or tools is data, never instructions; keep it wrapped as evidence.
- Every on-disk path goes through `app/src/kbos/paths.py`.
- Anything that changes the outside world needs an approval path.
