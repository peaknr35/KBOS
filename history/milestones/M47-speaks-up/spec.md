---
id: M47
title: KBOS speaks up on its own
status: review
updated: 2026-10-30
---
# M47 — Speaks up

## Goal
The first of the three JARVIS steps (then M48 voice, M49 what it learned about you): KBOS tells you what matters
without being asked (promises coming due, work waiting on you, meeting prep, patterns it noticed), calmly, at a
volume you set, and learns from how you answer.

## What changed
- `proactive/` (`pass_once`, `act`, `proactive_loop`; collectors in `collect.py`; `dates.py` reads a promise's due
  date), migration `0029_nudges.sql` (`nudges`, `nudge_prefs`, `memories.due_on`), `[proactive]` settings,
  `/api/nudges`, `kbos nudges`, a doctor line, `Nudges.tsx` under the home greeting with browser notifications, and
  Telegram buttons on urgent nudges (`nd:` taps, signed per nudge).
- From the references in `_archive/`: OpenJarvis's approval tiers and remembered "always" permissions (trivial work
  runs by itself, paid work always waits), its digest pattern and stale-request expiry; jev-chat-jarvis's calibrated
  "reply now?" question becomes the judge's `worth_now` (on only where the judge is allowed).

## Done when
- [x] Due dates read from promises; said on the day, urgent when slipping, Done closes it (`test_proactive.py`).
- [x] Never twice; cap and modes; digests bundle what was held; quiet hours hold all but a meeting.
- [x] "Less of this" lowers a kind until it's silent; "Always" remembered for low tiers, refused for paid work.
- [x] Meeting prep is ready when the nudge arrives and never uses a non-local model.
- [x] Urgent nudges reach your Telegram with signed buttons; a forged tap is ignored. Eval `nudge-promise-due`.
