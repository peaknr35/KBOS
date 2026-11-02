# The session observer, and the roads not taken (M67)

## Memory that watches the whole session
`kbos context` gives a new Claude Code session your project's memory before you type (M66). Then the conversation moves
on: you change topic, hit the same error three times, or propose something an old decision ruled out. The history is
still in KBOS; nothing was looking for it at that moment.

The observer is that look. It has two halves:
- **In the background** (inside `kbos up`), it reads each new prompt, keeps a running sense of the session's topic, and
  notices a **drift** (a new subject) or a **stall** (the same prompt again and again). A prompt that reads like a
  correction ("no, I meant…") is never treated as a stall: you insisting on something is not you being stuck.
  On a trigger it looks through your memory and prepares up to four short offers: a past fix, an analogous case, an
  earlier decision that disagrees, a looser tangent. At least one always comes from outside the current project, because
  that outside structure is the point; with nothing from elsewhere it offers nothing.
- **On each prompt**, a tiny hook reads that prepared offer and decides: fresh enough, confident enough, not too often,
  short enough. Then it prints one small block, or nothing.

It starts **log-only**. For days it records what it *would* have said and prints nothing. You label those offers
(`kbos observer label`); `kbos observer speak` turns printing on only once 50 labelled offers are at least 70% useful.
`kbos observer quiet` goes back; a `KILL` file in `data/observer/` stops it entirely. It never writes your memory, and it
never speaks inside KBOS's own worker sessions.

Turn it on with `[observer] on = true`, then `kbos connect claude-code --hook` (it shows the settings change and asks).
Check on it with `kbos observer status`.

## Options that lost still teach
When the council decides, the options it turned down used to vanish into one list. Now each losing option (not the
winner, not "Don't do it") becomes a **counterfactual note** with six parts: what the debate surfaced, the best argument
for it, where the lesson might transfer, why it lost (the scores), "never built", and what would change the call.

Its first line is `SYNTHETIC COUNTERFACTUAL // this option was never shipped`, and recall shows it as
`[note, COUNTERFACTUAL]`, so no model mistakes a road not taken for something you did. It never replaces or disputes a
memory, never feeds a claim, and stays out of the session brief and nudges.

Code: `app/src/kbos/observer/`, `app/src/kbos/memory/semantic/counterfactual.py`.
