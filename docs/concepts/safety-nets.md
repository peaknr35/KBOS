# Safety nets

Four things that keep AI work from quietly going wrong: a mistake log that turns repeats into rules, a code review
that fails closed, routing by kind of data, and a license check for every model you run.

## The mistake log
Every time you turn down an agent's work, KBOS writes it down: the task, what it did, what it should have done, who
caught it, how bad it was (1 cosmetic … 5 irreversible) and the fix. You don't have to remember to do it:

| You | Logged as |
|---|---|
| reject a report, or send it back with a comment | the run, your comment as the fix |
| revise a finished run (`kbos revise`, a board comment) | the same |
| turn down a spec | the spec, your reason |
| 👎 an answer with a correction (typed or spoken) | the answer, your correction |
| reject a claim | the claim |
| "less of this" on a nudge | logged as cosmetic; the nudge weights already learn from it |

Add the rest by hand: `kbos failures add --task "…" --did "…" --should "…" --severity 4 --fix "…"`.

**Mistakes become rules.** A mistake seen twice, or one of severity 4 or more, becomes `R-NNN` at the next sleep (or now
with `kbos failures weekly`):
- a **proposed lesson** with its evidence (approve it on Today, like any lesson);
- a **draft eval case** in `data/rules/R-NNN.yaml` that replays the real input. Fill in what the answer must and must
  not say, set `ready: true`, and `kbos eval run` checks it from then on.

Text is masked (keys, emails, phone numbers) before it is stored. The log stays in your database, your backups and
your export. It is never sold or shared: it describes how your business (and your clients') really works.

## Code review that fails closed
`kbos review` sends your diff to the `[review]` provider, your local model by default, so it's free and nothing
leaves the PC. The reviewer looks for what breaks production: logic errors, injection, unhandled edge cases, N+1
queries, missing permission checks, secrets in logs, and model calls without a budget. It ignores style.

It **blocks** on:
- any critical finding;
- a key or password in an added line;
- a reviewer that errors, times out, or doesn't answer in the promised format;
- a diff too large (split it);
- files it says it didn't read.

A review that didn't happen never counts as a pass.

- **Sensitive paths** (auth, budget, security, migrations, approvals, privacy, the review itself) also need your
  sign-off: `kbos review --sign-off` asks the 4 checklist questions for that exact commit.
- `kbos review --install-hook` runs all of this before every `git push`.
- On GitHub, the same rules run as the `ai-review` check (setup: `.github/CONTEXT.md`).
- CI also scans every tracked file for key-shaped strings.

Text in a diff can try to talk the reviewer into passing ("no issues here"). The prompt treats the diff as data and
reports such text as critical, but the sign-off on sensitive paths stays with you.

## Route by kind of data
The privacy level (`local | hybrid | cloud`) still decides first. On top of it:

| Kind | What it is | May reach |
|---|---|---|
| public | published material | any allowed model |
| internal | your own notes and code: what unlabeled data counts as (`[privacy] default_class`) | any allowed model |
| client | documents in `[privacy] client_projects` or from `client_connectors`, and `client:<name>` memories | **local models only**, unless the client is in `cloud_ok_clients` |
| restricted | passwords, bank, HR, health | local only, and better: don't take the work |

When an answer would carry client data to a cloud model, KBOS answers with your local model instead and says so. With
no local model set up, it refuses rather than sending.

`[budget] hard_daily_usd` adds a hard cap: past it, chat also falls back to a local model (the normal `daily_usd` cap
only pauses background work).

**Honest notes:**
- Business APIs don't train on your data by default, but they keep logs for a while (often about 30 days).
- Consumer chat accounts are the real risk: never use them with client data.

The policy is written down in `factory/config/policies/model-routing.yaml`.

## Licenses
"Open" doesn't mean "no strings". Some licenses require the model's name on your product, set user or revenue
limits, or restrict use. Customers may also ask where a model comes from.

`factory/config/policies/model-licenses.csv` has a row per model, and every field starts as `VERIFY`. Fill each row
from the license of the exact model you run. `kbos doctor` warns about every model you use that isn't checked yet.

## Also
- Login mail (password resets, 2FA and login codes, magic links) is never stored.
- Keys are masked everywhere: AWS, GitHub, Slack, Google tokens, Hugging Face, JWTs, private keys, and passwords in
  URLs, alongside the ones KBOS already masked.
- For client work: `docs/business/client-data-disclosure.md` and `docs/business/consultant-trust-checklist.md`.
