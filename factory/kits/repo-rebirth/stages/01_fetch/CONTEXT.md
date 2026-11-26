# Stage 01 — Fetch into quarantine

One job: copy the target's files into a read-only quarantine without cloning, installing or running anything.

## Inputs
| Layer | Path | Sections | Why |
|---|---|---|---|
| 4 | `../../run.json` | target, kind | what to fetch and how (repo, archive or live app) |

## Process
1. Script: `fetch_repo.py` (repo or archive) or `fetch_app.py` (live app, JavaScript off).
2. Refuse links, devices, path traversal and anything over the size caps; store every file 0444.
3. Write the manifest and record a `fetch` event in the ledger.

## Outputs
| Path | What |
|---|---|
| `output/fetch-manifest.md` | source, commit, tarball SHA-256, file count, refused entries |
| `output/repo-meta.json` (optional) | repo/owner age, stars, license (GitHub only) |
| `../../quarantine/` | the read-only source copy |

## Human check
- Manual mode only: confirm this is the repo and commit you meant.
