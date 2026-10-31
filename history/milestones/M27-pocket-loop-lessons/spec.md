---
id: M27
title: Pocket Mission Control, the KBOS Loop, saved lessons, the Agent Daily Log
status: review
updated: 2026-10-29
---
# M27 — Pocket Mission Control, the KBOS Loop, saved lessons, the daily log

## Goal
Concepts only, nothing copied or installed:
- **Your phone:** a Tailscale "pocket mission control" guide.
- **Quality loop:** a quality-control loop engine (a builder, a separate judge out of 100, loop until it passes).
- **Self-upgrade:** an agent that remembers your corrections (clean memory, saved lessons, compounding) and its
  safety rules (review weekly, compound only what's approved).
- **Daily log:** a daily work log in the vault.

NotebookLM (as a connector) and the Station view (StarNet's "rooms are teams, objects are tool grants") are **M28**.

## What changed
1. **The KBOS Loop** (`runtime/loop.py`, run kind `loop`).
   - **Inputs:** the task and what "done" means, a builder and a judge (`cheap` | `default` | `provider/model`), a pass
     score (85) and a round limit (4).
   - **The judge never equals the builder:** code refuses it.
   - **A round:** the judge answers in JSON (score, issues), which is validated and resent once. Code decides a pass
     against your threshold.
   - **Ends when:** it passes, the rounds run out, it stalls (two rounds without beating the one before), or the
     budget is gone.
   - **Kept:** `round-N.md`, `final.md` and `rounds.json` in the run's files, plus a vault page in `loops/`. The
     judge's recurring complaints feed lesson proposals.
   - **Ways in:** `kbos loop`, MCP `loop`, `/api/loops`, and the Loop screen.
2. **Saved lessons and objectives** (`memory/lessons.py`, migration 0018).
   - **Scopes:** all, role, team or specialist.
   - **In the prompt:** active lessons go into matching workers' instructions *before* KBOS's rules. They're capped,
     counted (`uses`) and listed in the context manifest (`lesson_ids`).
   - **Sources:**
     - you, with `kbos lesson add`, MCP `lesson_add`, or Today;
     - your revise feedback, with `kbos revise --keep` or "Teach the agents" on a run (Prime's `/refine`);
     - KBOS, which *proposes* a lesson when the same issue recurs in 3 runs of a scope. A proposal is never used
       until you approve it.
   - **Weekly review on Today:** proposed lessons, plus active ones unused for 30 days. Retiring a lesson is the
     rollback.
   - **Objectives** (`kbos goal`, Prime's `/go`) go into the director's prompt, Today and the daily log.
   - **Skill creator:** `kbos team new <key> --from-run <run>`.
3. **The Agent Daily Log** (`memory/daily_log.py`).
   - Built in code, with no model call, and written to the vault's `daily/` folder.
   - **Contents:** what finished (with results and cost), files, what's waiting on you, problems and fallbacks,
     lessons, decisions, objectives and spend.
   - **When:** at `[daily_log] at` (23:30) once per date, via the `team_loop` clock, or with `kbos log`.
4. **Pocket Mission Control.**
   - **The phone door** (`api/remote.py`): `kbos up` opens a second listener on 127.0.0.1:8789 when `[remote]
     trust_tailnet` is on. There, and only there, your Tailscale login plus your tailnet host count as you.
     Everything else on that port is refused, and the main port is unchanged.
   - **`kbos remote tailscale|status|off`** (`cli/remote.py`) runs `tailscale serve` and saves `[remote]`. You
     install Tailscale and sign in yourself.
   - **The phone app:** a PWA (manifest, icons, a service worker that caches only the shell and never `/api/`) that
     starts at **Pocket**: Inbox with buttons, roster, start a team or a loop, spend, the daily log.
   - **Telegram alerts and replies** (`notify/`):
     - every Inbox item once, edited to Handled when resolved;
     - finished and failed runs, and the daily-cap pause;
     - buttons signed with an HMAC that answer the right item;
     - a reply to a question answers it.
     Only your chat is read, by long polling (no webhook). Quiet hours are honoured, nothing old floods in when you
     turn it on, and a second poller turns replies off.
   - `kbos notify test`; doctor rows; `docs/connect/phone.md`.
5. **Fixes along the way:**
   - the eval sandbox now gets its own wiki folder, so vault-writing cases never touch your vault;
   - first writes create `data/` if it's missing.

## Done when
- [x] **Loop:** passes after rounds (54 → 69 → 84 → 99 on the stub), stops at max rounds, stops on a stall; the
  judge ≠ builder rule holds; files and the vault page are written.
- [x] **Lessons:** scope order, cap; only active ones reach the prompt, before KBOS's rules; proposals need 3 runs and
  approval; retire = rollback; `--keep`; `--from-run`; objectives only for the director.
- [x] **Daily log:** contents, once per date, rewritten not duplicated.
- [x] **Notify:** once each, edited when handled, buttons answer the right task, forged chat or HMAC ignored, quiet
  hours, no flood.
- [x] **Phone door:** owner login on the remote port only; wrong login, host or port refused; off by default.
- [x] Evals: `loop-passes-after-rounds`, `loop-judge-not-builder`, `lesson-reaches-the-prompt`,
  `proposed-lesson-not-used`.
- [ ] Live: a real loop (Haiku builder, Sonnet judge), `kbos notify test`, one Inbox item answered from Telegram.
- [ ] Tailscale on the owner's PC and phone. The owner installs it and signs in; then `kbos remote tailscale`.

## Not done (on purpose)
- **A team seat with `loop:`** (a seat's file refined by the loop before it counts). The loop exists and seats
  deliver files, but joining them needs the writer to read a refined file instead of the seat's evidence. That's
  next, alongside M28.
- **Prime's autonomous mode and heartbeat** aren't new code: they map to scheduled teams (M26), budgets and the
  verifier / loop gates.
