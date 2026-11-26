---
id: M69
title: Accountable work — verified receipts first, earned trust second, credits last
status: proposed
updated: 2026-11-03
---
# M69 — Accountable work (proposed, not built)

> Gate: build only after one outside pilot. No code until then. Brainstormed 2026-11-03.

## Context
The owner's idea: every AI output gets a receipt ID (M68). When a human confirms the work was good, that receipt
earns something.

The reviewer's core point fits KBOS: keep **evidence that work happened** apart from **evidence that it was good**.
The aim isn't "AI outputs become money". It's "AI work becomes accountable enough to attach value to".

Owner decision (2026-11-03): brainstorming only, **no code. Build after one outside pilot.** Open before building:
how the 30-day window treats reversals, and the exact routing and budget formula.

## What KBOS already has (most of the reviewer's ladder)
| Reviewer's piece | Already in KBOS |
|---|---|
| Context snapshot ("what was the agent given") | M68 capsules `ctx_…`: immutable, parent chain, labels |
| Submission receipt | M68 receipts `rcpt_…`; run ids; board cards |
| Tasks with criteria | the board (`board/__init__.py`, statuses inbox→next→doing→waiting→done), the loop's `--done` bar, specs, rubrics (`runtime/rubrics.py`) |
| Independent checks | evals, `codecheck.py`, the loop judge, the sandbox |
| Human approval | `approvals` (approved / rejected / revise) in `runtime/scheduler.py answer_task`; board draft approve |
| Rejections teach | the mistake log by agent and model (`memory/procedural/failures.py`), lessons |
| Budget enforced by the backend, keys never given to the model | the `[budget]` daily cap, `max_budget_usd`, M65 grants, secrets in `.env` only |

## What is genuinely new (the spec)
1. **The work receipt** (table `work_receipts`): it links task, `ctx_` snapshot, criteria version, agent or model,
   the artifact path, and the **artifact sha256**.
   - The original is never rewritten. Checks and verdicts are linked rows.
2. **A verdict is bound to the exact artifact.** A verdict records the artifact hash it saw. If the artifact
   changes, the old approval no longer applies and the work needs a new review.
3. **Human verdicts count, judge verdicts are only shown.** An AI never approves its own work or another AI's.
   Submitted text is data, never reviewer instructions (the M68 evidence framing).
4. **Earned trust (the reward that changes outcomes):**
   - per agent and model, the approved rate over 30 days (`kbos record`, MCP `track_record`);
   - after at least 5 verdicts, it chooses who gets the next task of that kind, and a per-run budget multiplier
     (0.5–1.5×) that never passes the daily cap.
5. **A review ledger, with no settlement step.** There's no payment or balance yet, so this milestone has no
   "settled" state.
   - **Review events are append-only.** Each receipt contributes at most one effective human verdict to the rate.
     A reversal supersedes or revokes the earlier verdict without deleting history. Retrying the same review
     request has no extra effect.
   - When it's built, define how the 30-day window treats a reversal, so reversing an old review doesn't make old
     work look recent.
   - **Revision requests** and unreviewed submissions stay visible but **don't count** in the rate.
   - **One receipt is one immutable artifact.** Changed output gets a new receipt linked to the old one.
   - **The rate** = approvals ÷ (approvals + rejections), counting the human verdicts in force for **the same task
     kind** in the last 30 days.
   - **The policy applies only with at least 5 such verdicts in that task kind.** Below that, the default routing
     is used.
   - **Routing and the budget ceiling are worked out fresh** from the current record each time a task is
     assigned. They're never stored as a balance.
   - **A reversed or expired verdict affects later assignments only.** It doesn't undo completed runs or recover
     budget already spent. Active runs stay under the existing budget and grant controls.
6. **Anti-gaming checks** (each one a test):
   - workers can't write the acceptance tests;
   - duplicate review requests can't create duplicate events or count the same receipt twice;
   - a changed artifact needs a new review;
   - shared context is checked against grants;
   - there's an appeal path: you can reverse a verdict, and the reversal is logged.

## Explicitly out (now)
- Real money and payouts to accounts;
- tradable tokens and blockchain (ERC-8004);
- pay-per-call (x402);
- agents hiring agents with earned credits;
- training on approved examples (export only, later).

Reason: one person's local tool, the $1/day cap, and no outside users yet. Revisit only if pilots ask for it.

## Why after a pilot
This would be the fourth freeze exception in four days (M66–M68). The pattern: new ideas jump ahead of demos and
outside installs. A pilot also answers the real question first: does anyone besides the owner review AI work in
KBOS often enough for a track record to mean something?

## Verification (when built)
- Unit tests for each item in "What is genuinely new" 2, 5 and 6.
- A stub eval: the policy produces the specified routing preference and budget **ceiling**. A bigger ceiling
  allows spending; it doesn't encourage it, so "spent more" is never a success condition.
- `pytest`, `ruff`, `check_icm`, strict stub evals.

## The pilot's deciding question
Do users produce enough real reviews, across competing agents on comparable tasks, for earned-trust routing to beat
the default? Until that's answered:
- the receipt and review history have clear value now;
- adaptive routing stays a hypothesis to test.
