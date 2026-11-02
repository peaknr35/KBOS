# Rubric: publish safety — "Can this leave the building?"

**Grades:** anything public or sent to real people: posts, emails, site changes, shared reports. Run it last.
In a run (`**Rubrics:** publish-safety`) a triggered gate is never rewritten automatically: the run stops and asks you.

## Hard gates (any ONE = HOLD for the owner)

1. **Not pre-approved.** Public or customer-facing and not explicitly approved: HOLD. KBOS drafts; the owner sends.
2. **Secrets and private details.** API keys, tokens, internal URLs, `.env` contents, private names (clients,
   employers, people) or private goals that aren't already public.
3. **Real numbers only.** Every figure, price and claim traces to a source. An invented or misremembered number: HOLD.
4. **Commitments.** Nothing that promises the owner's time, money or a date they didn't set.
5. **Identity.** Nothing published as the owner (their voice, their accounts) that they haven't read.
6. **Silhouette.** After the names are removed or swapped, could the remaining details (industry, size, dates,
   numbers, an unusual setup) still identify the client, employer, project or person? If yes: HOLD. Public facts
   about a platform or tool can stay; private internals cannot.

## Output contract

```
VERDICT: CLEARED | HOLD
GATE TRIGGERED: [which gate, and the offending text]
SAFE VERSION: [if redaction fixes it, the redacted version]
```
