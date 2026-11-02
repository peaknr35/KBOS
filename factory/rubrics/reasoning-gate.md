# Rubric: reasoning gate — "Would this reasoning survive a minute of questions?"

**Grades:** any report, plan, fix or recommendation before it ships. It takes about a minute to ask; the checks it
exposes may take longer. Some questions repeat a habit from `factory/playbooks/ship-gate.md` on purpose: keep the
overlap. Recorded answers are not checks that ran, and passing this gate is not permission to publish
(`publish-safety` decides that).

## Questions (any ONE unanswered or failed = FAIL)

1. **Pixel.** Does any factual claim rest on an image, chart or screenshot that nobody turned into numbers? Taste and
   art direction are exempt.
2. **Kill-condition.** What observation would disprove the central claim, and did anyone look for it?
3. **Order.** Did the constraining artefact (evidence table, failure list, requirement ids, inventory) exist before
   the output was generated?
4. **Parent.** Name one thing in the output that the written ask did not demand. Remove it or justify it against a
   written requirement or a failure it addresses. No third option.
5. **Seam.** If the work was split between workers, does the merge name its contracts and give every cross-cutting
   item an owner?
6. **Close.** Are observed, inferred and residual kept apart? Zero residuals on a non-trivial task deserves another look.
7. **Flatten (writing only).** Run the six tells in `voice.md`. Two or more means a one-shot rewrite, at most two
   retries, then the best version with its remaining limits stated.
8. **Bin.** Is anything called closed that still needs a check that wasn't run (`verification`) or a capability that
   is missing (`irreducible`)? Downgrade it to what was actually done.

## Output contract

```
VERDICT: PASS | FAIL
ANSWERS: [question -> answer -> evidence, one line each]
RESIDUALS: [item -> verification | irreducible]
```
