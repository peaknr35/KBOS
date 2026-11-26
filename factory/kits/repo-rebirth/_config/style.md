# Rebuild Style Conventions

## Naming
- Python: `snake_case` fns/vars, `PascalCase` classes, `SCREAMING_SNAKE` constants
- TypeScript: `camelCase` fns/vars, `PascalCase` types/components
- Files: `kebab-case.ts`, `snake_case.py`
- Modules: short, descriptive; `http`, `db`, `api` OK; `mgr`, `ctrl`, `svc` not

## Folders
- One concept per folder. No `utils/` dumping ground.
- Entry at `src/<pkg>/__main__.py` or `src/cli.ts`
- Tests mirror source: `src/foo/bar.py` → `tests/foo/test_bar.py`

## Comments
- Docstrings/JSDoc on public functions. Explain WHY, not WHAT.
- Inline only for non-obvious choices (perf, gotchas, doc refs)
- No `# TODO` without date + owner

## Errors
- Explicit. No bare `except:`. No swallowed promises.
- Bubble to single top-level handler per entry point.

## Deps
- Prefer stdlib. Prefer one solid over three brittle.
- Every dep gets a one-liner in DEPENDENCIES.md.

## No emojis in code, comments, or logs. Plain text.
