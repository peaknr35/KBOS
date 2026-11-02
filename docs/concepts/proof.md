# Proof: showing KBOS is worth it, with numbers you measured (M57)

Four tools for a pilot (or for yourself). None of them estimates anything: each number comes from something a person
did.

## Approved answers: the answer you signed off
When an answer is right, make it the official one: `kbos answers from <answer-id>` (or the dashboard's "make this the
official answer", `POST /api/answers/from/<id>`), or write it yourself with `kbos answers add "<question>" "<answer>"`.

Asked again, in other words too, KBOS gives that answer instead of searching and writing a new one. It's labelled
"Approved by you on <date>", comes with its sources, and costs nothing (no model call).

When a document it cites changes, the approved answer is **not** given. KBOS answers fresh and `kbos answers list`
marks it "re-check", so an outdated official answer never goes out. Approving a new answer to the same question
retires the old one.

Only a person approves. AI tools can read the list (MCP `approved_answers`) but no tool, worker or agent can approve.

## Time saved: timed, not guessed
- The usual way: `kbos timer add "find the warranty terms" --baseline --minutes 12` (a stopwatch, the ticket system).
- With KBOS: `kbos timer start "find the warranty terms"` when the question comes in, `kbos timer stop <id>` when a
  person agrees the answer is right. Add `--held` / `--came-back` when you know whether the fix held.
- `kbos timer report` shows the medians, the minutes saved per case, how much faster it was, how many fixes held,
  and the cost per assisted case (from the recorded model usage in that window).
- `--save` records it as a MEASURED claim in your proof folder, which `kbos pitch` can use.

## With vs without: the same model, the same questions
`kbos acceptance --compare` runs your own setup questions twice: once as a plain model that never sees your
documents, once with KBOS. Both are scored by code: right answer, answered with a source, and numbers found in
neither the right answer nor the answer's own sources. The right answers you gave never reach either prompt. `--save` records both scores as one claim:
"with KBOS 12 of 13, plain 5 of 13".

## The trust ladder: how much memory decides on its own
`[memory] trust_level`:
- **gated:** everything memory picks up from chat waits for you.
- **review** (the default for new installs): what you say is kept, and when you say it changed ("I moved to
  Berlin") it replaces the old value, kept as history. Two things you said that disagree are both kept and shown as
  DISPUTED. Anything from someone else (another AI tool, a document, an agent) waits for you (M61).
- **auto:** kept or flagged on its own, from anyone; only your explicit word replaces what you wrote or approved.

`kbos memory ladder` shows your record (how many of its proposals you approved). After 20 reviews at 90% or more
(or 50 at 95%) it suggests the next level. It never moves on its own.
