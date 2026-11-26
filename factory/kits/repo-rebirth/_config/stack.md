# Default Rebuild Stack

## Primary language
Python 3.12

## Web / UI
TypeScript + Next.js 15 (App Router)

## Systems-level
Rust (edition 2024)

## Project scaffolding

### Python
- `uv` for deps, `ruff` for lint+format, `pytest` for tests
- `src/<pkg>/`, `tests/`, `pyproject.toml`

### TypeScript
- `bun` (or `pnpm`), `biome` for lint+format, `vitest` for tests
- Standard Next.js layout

### Rust
- `cargo`, `clippy`, `rustfmt`, standard crate layout

## Paths
- Quarantine root: `~/repo-rebirth-workspace/`
- Rebuild root: `~/projects/`
