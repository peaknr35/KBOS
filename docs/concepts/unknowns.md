# Unknowns: research that ends in a decision

Reading is easy to mistake for progress. In KBOS a research question is an **unknown**, and an unknown has a job:
it names the decision it affects, the evidence that would answer it, the cheapest way to get that evidence, and a
time limit. It ends in one of three outcomes: **proceed**, **change** or **stop**.

## The rules

- **No decision, no queue.** A question that affects no decision waits under *later*, because it can't change your
  next step. Name the decision (an existing `dec_…`, or in words, which opens a draft decision) to open it.
- **At most 5 open.** Research can't outgrow building. Answer or park one to make room.
- **Answering settles the decision.** The finding becomes the decision's evidence, "revisit when" goes into what
  would change it, and a draft decision becomes yours. A decided record is never rewritten: a new one is recorded.
- **The next step goes on the board**, with a done-when you can check.
- **Overdue ones show on Today.** When the time limit passes, decide with what you have, or park it.

## Use it

```bash
kbos unknown add "Do article imports need a background worker?" \
  --decision "Synchronous vs queued imports" --test "import 10 varied URLs and time them" --due 3d
kbos unknown list
kbos unknown answer unk_… --finding "9 of 10 under 2 s; one took 14 s" --outcome proceed \
  --revisit "imports regularly take over 5 s" --next "Keep imports synchronous, log slow ones" \
  --done-when "an import over 5 s shows in the log"
kbos unknown park unk_…
```

Any connected AI tool can use the same queue through MCP: `unknowns`, `unknown_add`, `unknown_answer`.

## Three kinds of unknown

| Kind | Example | Cheapest evidence |
|---|---|---|
| product | Would this workflow actually help me? | do it by hand, or show a mock-up |
| technical | Can this library extract the content I need? | its documentation, then a small spike |
| design | Do I need background processing? | measure the workload on representative cases |

Learning more about databases won't tell you whether someone needs the product. Pick the evidence that fits the
kind of question.
