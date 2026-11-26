# KBOS principles

KBOS is not a second brain that remembers everything. It keeps **what's true now, who decided it, and what a change will
break**, and tells every AI tool before it acts. These nine rules decide what gets built. A feature that serves none of
them doesn't get built; a feature that breaks one doesn't ship.

Evidence grades: **A** strong research · **B** early research · **C** expert view · **P** proven by KBOS's own test.
Today no rule is above B: every source is an abstract or a summary, not yet read in full (the full cards live in the
owner's business workspace, `00_foundation/evidence/library.md`).

| # | Rule | Evidence (grade) | What it forbids | How it's checked |
|---|---|---|---|---|
| P1 | **Only the owner changes what's true.** An AI tool, a script, an import or a teammate can propose; only the owner's explicit word replaces a kept fact | Memory poisoning studies: normal use can plant false memories, and freer memory writes are easier to exploit ([MPBench](https://arxiv.org/html/2606.04329), [MemoryGraft](https://arxiv.org/html/2512.16962)) (B) | any write path where a non-owner source supersedes a fact | `test_correction_trust.py`, `test_mcp_writer.py`, `test_memory_rest_writer.py`, eval `memory-ai-claims-need-you` |
| P2 | **Serve the current state, not all of history.** Pick the current value by rule; keep history, but don't hand it to a model as if it were true | Choosing the current value by a fixed rule, outside the LLM, beat 22 memory systems on changing facts ([arXiv 2606.01435](https://www.alphaxiv.org/abs/2606.01435)) (B); the field is moving from recall to validity (STALE, StateMemBench) (B) | recall that returns superseded facts unlabelled | `valid_until` and supersession tests in `test_memory_temporal.py`; recall's DISPUTED label |
| P3 | **Say what a change touches before it happens.** Before an AI edits, it is told the decisions, folder rules and tests that the change affects | Telling an agent which tests a change touches cut regressions about 70%; procedure-only instructions made it worse ([TDAD](https://arxiv.org/abs/2603.17973)) (B); most models break earlier behaviour over many changes ([SWE-CI](https://www.emergentmind.com/papers/2603.03823)) (B) | building a change guard before the hand test shows it helps | `history/milestones/M71-change-guard/hand-test.md` |
| P4 | **Smaller context beats bigger.** Load the one folder, the one contract, the few facts the task needs | Every model tested degraded as input grew, even on simple tasks ([context rot](https://hamel.dev/notes/llm/rag/p6-context_rot.html)) (B) | "just add it to the context"; folder guides without a Skip line | `check_icm.py` (contract count, size limits); the walk test |
| P5 | **Every claim carries its label and its source.** Measured, they said it, planned or simulated; a number without a source is removed | Developers believed AI made them 20% faster while measured 19% slower ([METR](https://arxiv.org/pdf/2507.09089)) (B): feelings aren't evidence | simulated buyers as demand; unlabelled numbers in pitches or docs | the evidence ledger; `receipts` skill checks |
| P6 | **The owner's words stay constant across models.** Their terms, rules and standing answers go to every AI tool the same way; KBOS never adds values of its own | Each model mirrors its own mix of vocabularies and its maker's rules ([Van Clief, 2024](https://www.vcwriting.com/post/when-machines-learn-morality)) (C) | model-specific answers to questions the owner has answered; KBOS-authored values | vocabulary, standing answers and `never_recommend` evals |
| P7 | **A model may propose and surprise; only the owner originates what's true.** Every AI contribution is labelled as the AI's until the owner accepts it | Lovelace ("no pretensions to originate") and Turing (machines still surprise) ([Van Clief, 2023](https://www.vcwriting.com/post/calculating-consciousness-ada-lovelace-and-the-discourse-on-thinking-machines)) (C) | an AI suggestion stored as the owner's fact | capsule labels (`ai_suggested`), proposed memories, the review queue |
| P8 | **Disclose by default.** Any answer or fact can show which parts came from the owner, which from which AI tool and model, and when. The owner's own questions, with known right answers, are what KBOS grows and measures against | Disclosing how, when and why each model was used made AI-assisted work acceptable to reviewers ([Van Clief, 2023](https://www.vcwriting.com/post/ai-in-academia-a-tool-a-threat-or-a-mirror)) (C) | hidden AI authorship; acceptance checks on generic questions instead of the owner's | memory origins (`kbos memory why <id>`), receipts, `kbos acceptance` |
| P9 | **Learn against a loss you can see.** Any number KBOS changes from feedback (link weights, ranking) must name the loss it lowers (wrong answers on the owner's own questions), use a chosen step, forget old evidence on purpose, and pass a nudge check | micrograd: learning is a loss, gradients, a small step and zero_grad; without zero_grad the loss climbed back above where it started (Karpathy's micrograd, via a video walkthrough) (C: a teaching implementation) | counters that only grow; hand-set step sizes treated as learned; learning that changes facts or trust (P1, P7) | `docs/concepts/how-kbos-learns.md`; M72's nudge test, once built |

## Feature admission test
Answer all five before a feature is specced. A "no" or a blank stops it.
1. **Which principle** does it serve (P1–P9)?
2. **Which step of the loop** does it close: act → change → break → notice → fix truth?
3. **Which signal** tells it what to do, and is that signal checked (a test, an eval, a hand measurement)?
4. **How would we know it's wrong?** Name the result that would make us remove it.
5. **Does it close a loop, or add a stock?** A feature that only stores more, shows more or adds a tool is a stock: it
   needs a stronger reason than one that closes a loop.

## Changing these rules
A principle changes only through a new ADR (`docs/decisions/`) that names the evidence card that changed it.
