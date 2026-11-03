# The shared board: people and agents on one list

> **Add-on, off by default, frozen until 2027-01-30** (KBOS Slim Core, M68). Turn it on with `[features] addons = ["board"]`: [add-ons.md](add-ons.md).

One board. You, the people you work with, and your agents work the same task list. The only difference between a
human task and an AI task is who it's assigned to and one label.

```
Inbox → Next → Doing → Waiting → Done
```

- **Inbox**: everything lands here first. Ideas, half-scoped tasks.
- **Next**: committed. The go column.
- **Doing**: in progress, by a person or an agent.
- **Waiting**: blocked on someone: you (`waiting-on:you`), a person, or an outside party (`waiting-external`).
- **Done**: finished and kept. Agents' results stay on the card.

## Three ways work moves
| | How | Where |
|---|---|---|
| Human → human | Assign a card to a person; "share" gives you the text to send (copy, email, WhatsApp link). KBOS never sends it. With a board token, a teammate opens the board themselves. | Board screen, `kbos task assign`, `kbos task share` |
| Human → AI | Pick what it should **deliver** and which **rubrics** check it, tag `agent-ready`, move to **Next**. An agent takes it, comments that it started, does the work, checks it (verifier, rubrics) and hands it back: Done with the result, or Waiting with a question. | Board screen, `kbos task add … --agent --next`, WhatsApp `/agent` |
| AI → AI | A working agent calls `board_add` to hand a follow-up to another agent or a person; it lands in your Inbox. External AIs (Claude Code over MCP) `board_claim` cards assigned to them. | worker tool `board_add`, MCP `board_*` |

**The label alone does nothing.** `agent-ready` is permission ("an agent may work this"); moving the card to Next is
the go signal. You can pre-tag cards while triaging without agents firing on half-scoped work. Only you start
agents: teammates and agents can add and tag cards, but they wait for you, unless you set
`[board] agents_may_dispatch = true` so an agent's own handoff can start the next agent.

## A title is enough: KBOS drafts the rest
Before a card becomes a run it needs questions, constraints and a testable Done when (the dispatch check, see
[second-brain.md](second-brain.md)). You don't have to write them: when a card moves to Next without them, KBOS drafts
the missing parts from the title, the deliverable and what your brain knows about it (project, related notes,
decisions, earlier runs), using the cheap model, then starts. A comment on the card says what it drafted; edit the
card or comment on the result to change course. What you wrote is never overwritten. **Fill in for me** on a card
drafts without starting, so you can check first. With no model answer, plain defaults are used (cite every claim,
start from your notes, read only). `[board] auto_draft = false` turns this off: then a card that isn't ready goes to
Waiting with what's missing.

## Brief it like a contractor who has never met you
A draft is a guess; your own words are better when you have them:
- **Done when**: testable. "Improve the landing page" bounces. "Rewrite the hero to lead with the case study, under
  40 words" passes.
- **Brief**: what and why. Bullets become the questions the agent works on.
- **Constraints**: a `Constraints:` line, then bullets (what must not change, sources, length).

A brief that is already a spec (starts with `#`) is used as is.

## The collaboration loop
Comment on the card. If its run is waiting on you, your comment is the answer. If it's done, your comment revises the
report from the same evidence and it's re-checked, so you never re-explain the task. The thread is the audit trail:
who moved what, what the agent did, what it found.

## Wired into the whole brain
A card is not a sticky note. It sees, and feeds, everything else in KBOS:

| Direction | What happens |
|---|---|
| Brain → card | **Context from your brain** (drawer tab, `kbos task context <id>`, MCP `board_context`): related notes, memories and approved claims, wiki pages, your decisions, other cards and earlier research runs, plus the project the card belongs to (guessed from your notes the first time context is gathered). |
| Card → agent | The run spec carries the card's **deliverable** (report, brief, table, presentation, decision, recap), its **rubrics** (graded before it comes back) and a *Context from your brain* section that points at the project, decisions, earlier runs and related notes. Memory text is never pasted into the spec: workers recall it themselves, fenced as data. |
| Card → brain | A finished card (by an agent or a person) leaves one memory, so recall, sleep and the next card know it happened. A *decision* card drafts a decision record linked to the card (`kbos decide confirm <id>`). |
| Brain → board | Sleep puts a review card in your Inbox when a decision's review date arrives, raises an insight for cards stuck in Doing or Waiting for a week, and any insight on Today has a **+ Card** button. |
| Brain view | Board activity lights the prefrontal cortex (planning) and, when an agent takes a card, the motor cortex; cards count as prefrontal neurons and open in the reader. |

Teammates with a board token see only their own cards (assigned to them, added by them, or waiting on them), never
the context tab: that comes from your notes and memory.

## Capture in under two seconds
- Dashboard: type in the Inbox box.
- Terminal: `kbos task add "Call the venue"`.
- Phone (WhatsApp): `/task Call the venue` → Inbox; `/agent <title>` plus brief lines and `done when: …` → Next,
  agent-ready; `/board` → what's waiting on you.
- Any AI tool connected over MCP: `board_add`.

Your morning briefing (`kbos today`) starts with what's waiting on you and what agents finished since yesterday.

## People and tokens
`kbos people list` shows you, every KBOS agent persona, and `claude-code`. `kbos people add Mira --contact …` adds a
person (contact stays local; it fills share links). `kbos people token Mira` gives a **board-only** token, shown once:
it opens `/api/board` and nothing else (no notes, memory, runs or settings). It requires `KBOS_API_TOKEN` to be set,
because without one anyone who can reach KBOS gets everything. Members change cards assigned to them or added by
them; viewers only read. `kbos people revoke Mira` ends it.

Code: `app/src/kbos/board/`, `app/src/kbos/api/routes_board.py`, `app/web/src/screens/Board.tsx`.
