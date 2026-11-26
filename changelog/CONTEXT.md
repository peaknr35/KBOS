# changelog/ — what changed, one file per update, and the CHANGELOG.md built from them

## Purpose
Each change to KBOS gets its own short file here. `ops/scripts/build_changelog.py` joins them into `CHANGELOG.md` in this
folder, which What's new and `kbos update` read. Never edit `CHANGELOG.md` by hand: edit here and rebuild.

## File map
| Path | What | Order in CHANGELOG.md |
|---|---|---|
| `CHANGELOG.md` | **built**, never edited: every entry joined, newest first | — |
| `_header.md` | the title and intro at the top | first |
| `unreleased/NNN-slug.md` | one change not yet released; `NNN` counts up (higher = newer) | next, newest first |
| `<version>.md` (e.g. `2026.10.29.1.md`) | one release, as users saw it | next, newest version first |
| `earlier.md` | what came before the first release | last |

## Work here (the contract)
- **Load:** this file, then only the newest few files in `unreleased/` to match their tone. Never `CHANGELOG.md` (it's
  built, about 750 lines).
- **Skip:** the release files and `earlier.md`, unless you're releasing.
- **Process:**
    1. Add `unreleased/NNN-short-slug.md`, with `NNN` one higher than the highest there.
    2. Start it with `## Unreleased — <what changed for the user>`, then short bullets in plain words: what changed
       *for you*, not which files moved.
    3. Run `python ops/scripts/build_changelog.py` and commit both the new file and `CHANGELOG.md`.
    4. Releasing a version: write `<version>.md` (heading `## <version> — <title>`) from the unreleased entries it
       includes, remove those entries, bump `VERSION` and `pyproject.toml`, rebuild. The release test checks that the
       newest dated heading is `VERSION`.
- **Outputs:** one entry file plus the rebuilt `CHANGELOG.md`.
- **Human check:** the owner reads the new entry in What's new (Today) and can tell what changed without opening code.
- **System role:** the record users and older installs read to learn what changed. One file per change keeps each
  edit small (no agent loads 750 lines to add five), and the build check stops the two from drifting apart.

## Verify
`python ops/scripts/build_changelog.py --check` · `.venv/Scripts/python -m pytest -q quality/tests/unit/repo/test_changelog_folder.py quality/tests/unit/repo/test_release_versions.py quality/tests/unit/system/test_update.py`
