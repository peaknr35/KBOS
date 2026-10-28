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

## Output contract

```
VERDICT: DONE | NOT DONE
REQUIREMENTS TABLE: [requirement -> ✓/✗ -> evidence]
UNVERIFIED CLAIMS: [anything asserted but not demonstrated]
```
