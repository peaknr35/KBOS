# Decisions: memory is not judgment

KBOS keeps three things apart: what you **recorded** (memories, with who wrote them), what the AI **concluded** (reports,
checked by the verifier), and what you **decided** (decision records). A fluent answer is not a sound one, so the
reasoning gets its own checks.

## 1. The verifier checks reasoning, not just citations
After every research run the verifier already checks that each citation exists and supports its sentence. It also asks:
- **logic**: does the conclusion follow from the cited findings, or go past them? (fails the report → one rewrite)
- **causal**: is correlation or a single case presented as cause and effect? (fails the report)
- **assumption**: what unstated premise does the conclusion need? (recorded, never fails the report by itself)
- **flips_if**: up to 3 uncertainties that would change the conclusion.

A passed report ends with **What this rests on**: the conclusion, the assumptions, and what would change it.

## 2. Decision records
```bash
kbos decide add "Launch in November" --conclusion "Launch" --assume "costs stay flat" --flips-if "runway < 3 months" --review 30d
kbos decide list            # or --due
kbos decide outcome dec_… "costs doubled in month two; should have waited"
```
- On the review date, sleep raises an insight ("how did it turn out?") and `kbos today` lists it.
- The outcome becomes a memory naming what was assumed, so the next similar question recalls it.
- A research run whose spec says `**Deliverable:** decision` leaves a **draft** record (by KBOS) built from the verifier's
  conclusion, assumptions and flips_if. It counts as yours only after `kbos decide confirm <id>`.
- Claude can do the same through MCP: `decide` (write) and `decisions` (read).

## 3. Test by changing premises, not by judging tone
Eval cases can carry `variants`: the same case with one premise changed, or only the wording changed.
`decision-premise-flip` changes six months of runway to two and expects the verdict to move from *launch* to *wait*;
`decision-paraphrase-stable` rewords the question and expects the verdict to stay. Run `kbos eval run --only decision`.

## What this is not
It is inspired by work that found narrow "logic" circuits inside language models (e.g. arXiv 2609.32907), but KBOS
cannot reach a hosted model's internals. These are behavioural checks of *your* system, not claims about how the model
thinks. Nothing here makes KBOS a mind; it makes its reasoning something you can inspect and challenge.
