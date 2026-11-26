# Stage 07 — Rebuild in a clean room

One job: write a fresh implementation from the spec while the source is sealed and off disk.

## Inputs
| Layer | Path | Sections | Why |
|---|---|---|---|
| 4 | `../04_understand/output/` | all | the frozen spec (only source of truth) |
| 4 | `../06_architect/output/` | all | the plan |
| 4 | `../05_design/output/` (optional) | all | design tokens |
| 3 | `../../_config/stack.md` | all | stack |
| 3 | `../../_config/style.md` | all | conventions |
| 3 | `../../_config/license.md` | all | license and copyright holder |

## Process
1. Script seals the quarantine (hashed archive, readable copy deleted) and logs `rebuild-start`.
2. Agent builds `{project}` with README (every env var), .gitignore, LICENSE, REBIRTH.md and tests, then runs `rrs.py done 07_rebuild`.
3. Scripts: `sbom.py`, `license_compat.py`, `copy_detect.py` (reads the sealed archive; nothing is unsealed).

## Outputs
| Path | What |
|---|---|
| `{project}/` | your codebase |
| `output/sbom.json` | dependencies with licenses |
| `output/license-compat.md` | license gate |
| `output/copy/copy-report.json` | copy-detection result |

## Verify
- Copy-detection is not FAIL (FAIL means rewrite the listed files from the spec).
- No dependency license conflicts.

## Human check
- Copy-detection REVIEW: `rrs.py approve 07_rebuild --ack copy --note` with your reason.
