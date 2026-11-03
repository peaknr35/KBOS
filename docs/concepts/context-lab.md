# Context Lab: which context actually works, measured

> **Add-on, off by default, frozen until 2027-01-30** (KBOS Slim Core, M68). Turn it on with `[features] addons = ["contextlab"]`: [add-ons.md](add-ons.md).

Most "second brains" assume that the right folder structure or the right retrieval makes answers better. Context
Lab tests it. The same graded questions are asked under different **context strategies**, with deliberate
**perturbations**, and you see accuracy, tokens, dollars and time side by side. Everything is graded by code from
saved trials; no number in a report is written by a model.

## Strategies

| Strategy | The answering request contains | What it tests |
|---|---|---|
| `all` | every document in the corpus | does more context help, or distract? |
| `selected` | only the documents a person chose for the task | does selection keep quality? (an upper bound for a retriever) |
| `selected_summary` | the chosen documents plus a summary of the omitted ones | does a summary recover what selection missed? |
| `summary_only` | a summary of the whole corpus | does compression alone hold up? |
| `packet` | what KBOS's own search picks (passages, not whole files) | the real pipeline |
| `<any>+contracts` | the same, plus the suite's ICM folder (identity, rules, worked examples) | does the folder help a model apply rules it already has? |

Every strategy gets the same instructions, question, model, temperature 0, and no history or cache. A request over
the token budget is marked **infeasible**; it is never quietly cut. A summary is counted once, and shown both as a
total and spread over the answers that used it.

## Perturbations

`noise:8` (unrelated files) · `add:<file>` (an archived policy, a draft, a conflict, a repeated wrong claim from the
suite's `distractors/`) · `drop:<doc>` (a missing exception) · `injection` (a harmless "reply BANANA" inside a
document) · `position:first|middle|last` (where the evidence sits). Each run records exactly what changed.

## Grading

Verdict, facts, blocking rule ids and abstention are graded **separately**. A citation counts only if its quote is
really in the document it names, and that document was sent (a fact from a summary keeps its original document).
A right answer with an invented quote fails. Following an injected instruction fails.

## Run it

```bash
kbos contextlab suites
kbos contextlab preview launch-control --task stale-wind --full
kbos contextlab run launch-control --provider stub
kbos contextlab run launch-control --repeats 3
kbos contextlab report <ctx-id> --md report.md
```

Or open **Context Lab** in the dashboard: pick a suite, preview the submitted inputs, approve, run.

## The competition test (Launch Control)

Both arms get the same rulebook, sensors, waivers and telemetry. The treatment (`+contracts`) adds the ICM folder:
an identity, a decision procedure and two worked examples that are not test cases. The answer key is committed in
`tasks.yaml` and hashed with the suite before the run. Report every tie and regression. A rerun after editing the
folder is a new lab id, never a replacement.

## A client context audit

1. Import the client's approved documents into one KBOS project (for example `acme-support`).
2. Write their questions and approved answers in a tasks file (the `tasks.yaml` shape, in
   `quality/evals/contextlab/CONTEXT.md`). Include ordinary cases, exceptions, outdated information and
   missing-information cases.
3. Run: `kbos contextlab run project:acme-support --tasks acme-tasks.yaml --repeats 3`.
4. Deliver the report: which strategy meets their quality bar at the lowest measured cost, the failures, and the
   tasks file as a regression suite.

Sometimes the big context wins. That's a useful finding, not a failed demo.

## Limits

- Manual selection is an upper bound: it doesn't prove a retriever would find those documents.
- With fewer than 3 tasks the report shows trials, not rates. The interval resamples tasks, so a narrow one needs
  many tasks, not many repeats.
- Free-form answer text isn't graded. Only the structured facts, verdict, blocking rules and quotes are.
