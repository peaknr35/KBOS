# Rules for every stage (Layer 3)

## Hard rules
1. **Never execute untrusted code.** No clone, install, build or run. Fetch is API or archive only, files stored 0444. The original runs only inside the sandbox command from `verify_diff.py --emit-docker`, after the user approves a logged unseal.
2. **Scan before reading.** Stage 02 runs before anyone studies the code. RED stops everything.
3. **The spec is the wall.** No code and no copied source prose in the spec. Once the source is sealed, the spec can't change.
4. **The source is sealed during the rebuild.** Unsealing between `rebuild-start` and `rebuild-end` breaks the clean-room window, and the certificate says so.
5. **Measure, don't assert.** Independence is shown by `copy_detect.py`. FAIL means rewrite from the spec.
6. **People own three acts:** acknowledgements with written reasons, signing the certificate, and running the deploy.
7. **Contracts are the source of truth.** The orchestrator reads each stage's Inputs and Outputs tables. If code and contract disagree, the run stops; fix the contract or the code, never work around it.

## What each tool can and can't establish
| Concern | Tool | Covers | Doesn't cover |
|---|---|---|---|
| Malware | `scan_repo.py` | known patterns, auto-exec vectors, obfuscation, Trojan Source, typosquats, OSV malware DB | runtime-only behaviour. CLEAR is not SAFE |
| Copying | `copy_detect.py` | code (incl. renamed copies), verbatim text, identical or similar assets | ideas and UX flows |
| Legal | `ip_risk.py` + counsel brief | copyright evidence, license class, patent/trademark/ToS signals | patents, trademarks, contracts: a lawyer's call |
| Process | `ledger.py` | tamper-evident record, sealed window, signatures | a full rewrite of the ledger (anchor the head hash publicly) |
| Features | `rev_investigate.py` | where a feature lives, the path it takes, libraries/SQL/IPC/network it uses; every claim cited and re-checked against the bytes | runtime behaviour unless `--runtime` ran; full control flow inside native functions |
| Structure | `icm_audit.py` | the four ICM rules, layer budgets, broken references | whether the workflow itself is a good one |

State the "doesn't cover" column honestly whenever you report results.
