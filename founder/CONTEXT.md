# founder/ — the business side of KBOS (private)

## Purpose
Holds the owner's commercial plan: the idea, the launch and 90-day kill criteria, pricing research, the business plan
and the pre-sale audit scorecard. Gitignored except this file; never imported by code, never shipped.

## Start here
- `audit/presale-gate.md` — the 5 pre-sale blockers and whether each passes (updated by M68)
- `launch.md` — Step 1 (fix blockers, test demand), the 30/90-day countdown, kill criteria

## File map
| File | Owns |
|---|---|
| `idea.md` | What KBOS sells, to whom, at what price (dual track: self-serve Pro + regulated SMB pilots) |
| `launch.md` | Launch plan, run sheet, Day-30 / Day-90 kill or pivot gates |
| `business-plan.md` | Unit economics, break-even, verdict (Unproven until a real buyer pays) |
| `pricing-curve.md` | Price sensitivity (simulated buyers) |
| `shark-tank-pack.md` | How the commercial pack was produced and audited |
| `audit/presale-gate.md` | Pre-sale gate scorecard |

## Inputs → outputs
In: owner decisions, buyer conversations. Out: priorities for `history/milestones/` (M68 = the pre-sale gate).

## May depend on / must not
- May use: nothing; these are documents.
- Must not: be committed (except this file), be ingested into the knowledge base by default, or contain secrets.

## Invariants
- Code never reads this folder. Marketing claims here must be backed by a test or eval in `quality/`.

## Verify
`python ops/scripts/check_icm.py`

## Read next only if needed
- `history/milestones/M68-presale-gate/spec.md` — the engineering side of the gate
Skip: everything here when changing code.
