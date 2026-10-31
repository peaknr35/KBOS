# KBOS speaks up on its own

KBOS doesn't only answer. About once a minute it checks whether there's something worth telling you, and says it
calmly: one line under the greeting on the home screen, with buttons to act on it.

## What it says
| Kind | When | Buttons |
|---|---|---|
| **Promises** | Something you committed to ("I'll send Northwind the quote Friday") is due today; once more, marked urgent, when it slips | Done · Later · Less of this |
| **Waiting on you** | An agent asks you something, a card waits on you, an agent finished, a decision's review date came, memories wait for your OK | Open it |
| **Before meetings** | 30 min before a calendar event: what your notes, memories and decisions say about it | Prepared (or Prep me) |
| **Patterns** | What sleep noticed: a recurring theme with no decision or card yet, a thread gone quiet | Make it a card · Have an agent look |

The due date of a promise is read from how you wrote it (today, tomorrow, Friday, next week, "by Nov 3", 2026-11-03).
No date in it, no nudge.

## How much, and where
- `[proactive] mode`: `few` (default; at most `max_per_day` = 5 between digests), `digests` (only urgent ones
  between), `all` (no cap). Urgent nudges never count against the cap.
- Digests at `morning` (08:00) and `evening` (18:00) bundle what was held, with the day's focus.
- Quiet hours are `[notify] quiet`: everything waits, except a meeting about to start.
- `route`: `urgent_out` (default; everything on the home screen, urgent ones also on your Telegram and as a browser
  notification), `everywhere`, or `per_kind` with a `channels` table. "Alert me in the browser" on the home screen
  asks for permission once. KBOS only ever messages **you**.
- With the TypeSafe judge on (cloud privacy level), a calibrated question decides whether a non-urgent nudge is worth
  saying now or in the digest; otherwise its score does.

## What it does by itself
After OpenJarvis's approval tiers:
- **Trivial, free, local** work (meeting prep on a local model) runs by itself when `act = "local"` (default), so the
  prep is ready when the nudge arrives. `act = "ask"` makes it wait for "Prep me".
- **Low** (make an Inbox card) waits for your tap; tap **Always** once and it stops asking.
- **High** (an agent run, which can spend from your daily budget) always waits for your tap. Never "Always".

## It learns what you want to hear
"Less of this" lowers that kind; acting on one raises it. A kind you keep turning down goes silent (urgent ones still
come through). Every nudge and your answer are logged as decisions (`kbos lab tasks`), so a small model can later be
measured against the rules (M52).

## Commands
`kbos nudges` (what it said) · `kbos nudges --all` (and what it's holding) · `kbos nudges run` (one pass now) ·
`kbos nudges do|done|later|less|always <id>` · `kbos doctor` (mode, today's count, channels).
