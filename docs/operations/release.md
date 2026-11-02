# Releasing KBOS to PyPI

A pip-installed KBOS has no repo around it, so the package carries what ships with KBOS in `kbos/_bundle/`:
- the factory rules, plugins, eval cases and trust benchmark cases;
- VERSION, CHANGELOG and `.env.example`;
- the built dashboard.

Your own files (`settings.toml`, `.env`, `data/`) are always created in the folder you run `kbos` from, never inside
the package. The bundle is made from `git ls-files`, so nothing untracked or private can get in.

## Build and check (no upload)
```bash
uv venv .venv-release && uv pip install --python .venv-release/Scripts/python.exe build twine
.venv-release/Scripts/python ops/scripts/build_release.py --out dist-release
```
This bundles, builds the wheel and sdist, runs `twine check`, and removes the bundle again.

## Try it like a new user
```bash
uv venv try && uv pip install --python try/Scripts/python.exe dist-release/kbos-*.whl
mkdir try-home && cd try-home
../try/Scripts/kbos install --yes
../try/Scripts/kbos doctor --quick
../try/Scripts/kbos serve
```
Checked 2026-11-01:
- `twine check` passes with no warnings;
- the wheel holds no private file;
- setup writes `settings.toml`, `.env` and `data/` into the folder;
- `doctor` reports the dashboard built and the right version;
- `serve` answers on `/healthz` and serves the dashboard;
- `ask` answers.

Optional parts install the same way: `pip install "kbos[secure]"` (encryption at rest), `"kbos[code]"` (exact code
graphs), `"kbos[voice]"`.

## Publish (the owner's step)
Bump `VERSION` and `pyproject.toml` `version`, then rebuild and run `twine upload dist-release/*` with your own PyPI
token. Do it from a clean checkout, so the dashboard build and the bundle match what's committed.
