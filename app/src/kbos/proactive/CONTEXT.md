# app/src/kbos/proactive/ — KBOS speaks up on its own (M47)

## Purpose
Decides what is worth telling you, when and where: promises coming due, work waiting on you, a meeting about to
start (with prep from your notes), patterns sleep noticed. One `nudges` row per thing said; you answer each.

## Start here
- `__init__.py` — `pass_once` (collect → rank → decide → deliver), `act` (your answer), `proactive_loop`, Telegram

## File map
| File | Owns |
|---|---|
| `__init__.py` | `offer` (once per fingerprint), `score` (urgency, due soon, your weight per kind), `pass_once` (expire, wake snoozed, digests, cap per `mode`, quiet hours), `_deliver` (home / Telegram / browser by `route`), `act` (do / done / later / less / always), `listing`, `proactive_loop`, `telegram_tap` |
| `collect.py` | `Candidate`; collectors `promises`, `waiting`, `meetings`, `patterns`; `gather`; `prep_brief` + `local_provider` (meeting prep, local models only) |
| `dates.py` | `due_date`: the due date written in a promise ("tomorrow", "Friday", "by Nov 3", ISO); None when unsure |

## Inputs → outputs
Reads memories (`kind='commitment'`, `due_on` from migration 0029), tasks awaiting input, board cards, decisions due,
insights, calendar events, your notes (prep). Writes `nudges` and `nudge_prefs` (migration `0029_nudges.sql`),
`activity(type="nudge")` (the home screen and browser alerts listen), judgments (task `nudge`, M52), and only on your
tap a board card (`card`, Inbox) or a started card (`agent`, Next → drafted → a run).

## May depend on / must not
- May use: storage, memory, board, notify (quiet hours, Telegram client, signing), tools.calendar, knowledge, judge, lab.judgments
- Must not: message anyone but you; start paid work without your tap; send meeting prep to a non-local model

## Invariants
- A fingerprint is said once. Urgent nudges skip the daily cap; quiet hours hold everything but an imminent meeting.
- Action tiers (after OpenJarvis's approval store): trivial runs by itself when `act = "local"`; low asks until you
  tap "Always"; high (spends money) always waits for your tap and can't be set to "Always".
- Telegram buttons carry an HMAC per nudge (`notify.sign`); Inbox items Telegram already sends aren't sent twice.
- "Less of this" multiplies the kind's weight by 0.6; below 0.3 a kind is stored but not said (urgent still is).

## Work here (the contract)
- **Load:** this file, then `__init__.py` (`pass_once`: collect → rank → decide → deliver; `act`: your answer).
- **Skip:** `notify/` internals (the Telegram client); `voice/`.
- **Process:**
    1. Reproduce in the nudge tests with a fixed clock.
    2. A fingerprint is said once; quiet hours and the daily cap hold everything but an imminent meeting.
    3. Never message anyone but the owner, and never start paid work without their tap. Run Verify.
- **Outputs:** code plus a test.
- **Human check:** The owner taps "less" and "do" on two nudges and sees the next pass respect both.
- **System role:** A closed balancing loop on its own noise: "less" multiplies a nudge kind's weight by 0.6, "do" by 1.1, and nudges expire in 7 days. One trap: three "less" taps drop a kind below 0.3, after which it is never shown, so it can never earn its weight back.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/runtime/test_proactive.py`

## Read next only if needed
- `docs/concepts/proactive.md` — what you see and how to tune it
- `notify/CONTEXT.md` — the Telegram bot this reuses
Skip: `app/web/`, `references-private/`
