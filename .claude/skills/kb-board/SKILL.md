---
name: kb-board
description: KBOS board: hand a task to an agent from a title and context, approve its draft, comment to revise or redirect, list, move
argument-hint: "<title> — <context> | waiting | approve <card> | <card-id> <comment> | show|move|next <card-id> [status] | open"
allowed-tools: mcp__kbos__board, mcp__kbos__board_context, mcp__kbos__board_next, mcp__kbos__questions
---

KBOS board: one stage, one job. Arguments: $ARGUMENTS
`open` → the screen `board` beside Claude (rules.md, rule 9).

## Inputs
- Layer 3 (factory): `../kb-brain/rules.md`: read it first.
- Layer 4 (this run): `$ARGUMENTS`, and the card(s) it names, from `mcp__kbos__board` / `board_context`.

## Process
Pick one case by the arguments, and do only that:
1. **Empty** → `mcp__kbos__board`: Next, Doing, Waiting as a table (id, title, who, status), then what waits on you.
2. **`waiting`** → `mcp__kbos__questions` (drafts, reports and worker questions, with run ids) **and**
   `mcp__kbos__board` with `status: "waiting"` (cards marked waiting-on:you). For each card, `board_context` says
   what it waits for. Show both lists.
3. **`approve <card or run>`** → only because the user typed it: `mcp__kbos__answer` with that run and `approve`.
   **`edit <card or run> <changes>`** → `mcp__kbos__answer` with the user's changes as the answer.
4. **`show <card>`** → `mcp__kbos__board_context`: questions, limits, Done when, comments, related notes.
5. **`move <card> <inbox|next|doing|waiting|done>`** → `mcp__kbos__board_move`, `author: "you"`. **`next`** → `board_next`.
6. **A card id, then text** → the user's comment: `mcp__kbos__board_comment`, `author: "you"`. A finished card goes back
   for a revision; a card in progress gets a new direction. Say which happened.
7. **Anything else is a new task.** Title = the text before the first ` — ` (else ` - `; else a title of at most 8
   words made from the text). A `:` inside the title stays part of it. Brief = the rest, the user's words kept as given. Don't invent questions, limits or a Done when: KBOS
   drafts them from the user's notes. Call `mcp__kbos__board_add` with `title`, `brief`, `agent_ready: true`,
   `status: "next"`, `author: "you"`, plus `deliverable` if the user named one (report, brief, table,
   presentation, decision, recap).

## Outputs
- New task: the card id, the run id, and the constraints and Done when KBOS drafted (from the card text).
  If KBOS says agents may not start, say so plainly. Then the `open` step with route `board` (skip it if the
  board window was opened earlier in this conversation), and the next moves: `/kb-jobs <run>` to watch it,
  `/kb-board <card> <change>` to change course now or revise once it's done.
- Other cases: the table or the one-line result, with ids.

## Verify
After `board_add` or `board_comment`, read the card back (`mcp__kbos__board_context`) and confirm the status and comment landed. Say what you saw, not what you expected.

## Gate (yours)
A board card starts at once: KBOS drafts the constraints and Done when itself. Your gates are (1) reading that draft in the reply, where a comment changes course, and (2) the finished result, which you accept or revise by comment. Research runs started elsewhere may wait for spec approval (`waiting`). Never approve for the user; a second similar revision → rule 7 (offer a standing rule).
