# Stage 11 — Rebrand, triage IP, certify

One job: remove every trace of the original's identity and produce an evidence-backed clean-room certificate.

## Inputs
| Layer | Path | Sections | Why |
|---|---|---|---|
| 4 | `{project}/` | all | the rebuild to sweep |
| 4 | `../01_fetch/output/fetch-manifest.md` | all | provenance |
| 4 | `../02_scan/output/scan-raw.json` | all | scan verdict |
| 4 | `../04_understand/output/spec-lint.md` | all | spec verdict |
| 4 | `../07_rebuild/output/copy/copy-report.json` | all | independence evidence |
| 4 | `../../ledger.jsonl` | all | sealed window and signatures |
| 3 | `references/brand-sweep-rules.md` | all | what counts as a leftover |
| 3 | `references/clean-room-cert.md` | all | certificate rules |

## Process
1. Script: `rebrand_sweep.py --apply` (exact matches auto-fixed; fuzzy matches go to you or the agent).
2. Script: `ip_risk.py` writes the triage and a one-page counsel brief.
3. Script: `clean_room_cert.py` fills every claim from evidence; blockers make it NOT CERTIFIABLE.

## Outputs
| Path | What |
|---|---|
| `output/sweep-findings.csv` | must be empty |
| `output/ip-risk.md` | copyright, license, patent, trademark, contract |
| `output/counsel-brief.md` | facts for a lawyer |
| `output/clean-room-cert.md` | the certificate |

## Verify
- Signature hash in the ledger matches the certificate on disk.

## Human check
- You sign: `rrs.py sign --name "Full Name"`. Software never signs for you.
