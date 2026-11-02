# Rubric: completeness — "Did the deliverable meet the spec?"

**Grades:** any deliverable that claims to be done. The verifier applies the same bar to every report through the
spec's `**Done when:**` line; use this rubric for a stricter, line-by-line pass.

## Checks

1. **Every stated requirement met.** Walk the spec (done-state, questions, constraints) line by line; each gets ✓ or ✗
   with evidence (a quote, a path, a source id). One unaddressed requirement = NOT DONE.
2. **Claimed artifacts exist.** Every file path, URL and id the deliverable mentions actually resolves. "Saved to X"
   where X doesn't exist = NOT DONE.
3. **Tested, not just built.** Code or automation was run once end to end, and the output of that run is included.
4. **Checkable in two minutes.** The handback gives paths, links and a short summary, so the owner can verify it
   without rebuilding the context.
5. **Failure honesty.** Anything skipped, partial or flaky is stated plainly at the top, not buried or left out.
6. **Kill-condition.** Name the observation that would prove the central claim wrong, and say whether anyone looked
   for it. No kill-condition on a claim that matters = NOT DONE.
7. **Honest close.** The handback separates what was **observed** (a number, a matrix, a named observation) from what
   was **inferred**, and lists the **residuals**. Each residual is binned:
   - `verification`: a check exists but wasn't run;
   - `irreducible`: the capability to check it is missing.
   A residual in either bin is "not yet checked", never "closed". Zero residuals on a non-trivial task is a reason
   to look again. "The fix worked" or "looks correct now" is not evidence on its own.

## Output contract

```
VERDICT: DONE | NOT DONE
REQUIREMENTS TABLE: [requirement -> ✓/✗ -> evidence]
UNVERIFIED CLAIMS: [anything asserted but not demonstrated]
RESIDUALS: [item -> verification | irreducible]
```
