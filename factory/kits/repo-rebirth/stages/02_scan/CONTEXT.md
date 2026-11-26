# Stage 02 — Scan for malware

One job: decide whether the quarantined code shows signs of malice before anyone studies it.

## Inputs
| Layer | Path | Sections | Why |
|---|---|---|---|
| 4 | `../../quarantine/` | all | the code to scan |
| 4 | `../01_fetch/output/repo-meta.json` (optional) | all | repo and owner age for the reputation layer |
| 3 | `../../_config/scan-allow.json` (optional) | all | your own reviewed suppressions |
| 3 | `references/scanner-patterns.md` | all | what each rule means, for explaining findings |

## Process
1. Script: `python -I scan_repo.py` (8 layers; `--online` adds the OSV malware database).
2. Never open files the scanner flagged as obfuscated or binary.
3. Report the verdict, coverage and residual risk. CLEAR is never called safe.

## Outputs
| Path | What |
|---|---|
| `output/scan-report.md` | verdict, findings by rule, coverage, residual risk |
| `output/scan-raw.json` | machine-readable findings |

## Human check
- RED: hard stop. Continue only with `rrs.py approve 02_scan --override-red --note`.
- YELLOW (manual/guarded): read the report and approve or abort.
