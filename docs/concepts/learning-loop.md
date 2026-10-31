# The learning loop: how KBOS gets better at your work

KBOS closes a learning loop, and every step waits for you before it sticks:

1. **Capture.** Finished work becomes experience.
2. **Recall.** That experience reaches the next similar task.
3. **Promote.** A pattern that keeps succeeding becomes a skill.
4. **Reflect.** What KBOS believes about you is distilled, with evidence.

(The design comes from MegaMind, an earlier workspace of yours, rebuilt on KBOS's own tables.)

## 1. Capture: finished work becomes searchable experience

When a run finishes done (the verifier passed it, or you accepted it with known issues), KBOS keeps one **work
record**: the brief, the done-when, the deliverable, how each rubric judged it, and the decisions it drafted. The
deliverable also goes into the knowledge base under the `work` collection, so "how did I do this last time?" finds
it. Failed and abandoned runs stay as episodes only: scratch work never becomes memory.

Every verification's rubric verdicts (pass and fail) and every `kbos grade` are stored too.

```bash
kbos work                       # the newest finished work
kbos work "kitchen quotes"      # finished work like this
```

## 2. Recall: the next similar task starts knowing how it went

Researchers, coders, analysts and writers get a **Similar past work** block: up to three finished runs like this one
(their outcome, rubric verdicts and an excerpt), plus what went wrong last time. It's labelled as data, not
instructions. The task's manifest records which runs it saw (`past_work_runs`).

## 3. Promote: skills from repeated success

Lessons come from repeated failures. **Skills** come from repeated success. When the same kind of work (the same
team, or the same goal) passes **three independent times**, `kbos sleep` proposes a skill: an SOP with when to use
it, its steps, the rubrics it always passed, what you check, and the three runs it came from.

- **Independent** means runs from the same card count once, and runs without a card count once per day. One job
  retried three times isn't a pattern.
- **Nothing is used until you approve it** (Today, or `kbos skill approve`). Edits wait for approval again.
- Each use is counted.

```bash
kbos skill review
kbos skill show <id>
kbos skill approve <id>
kbos skill propose --draft      # let a model write the steps (one model call)
```

## 4. Reflect: an owner model you approve

`kbos reflect` (also run by `kbos sleep`) proposes lines for your **owner model**, each citing its evidence:

| Section | Comes from |
|---|---|
| Preferences | preference memories |
| Voice | your `[assistant]` voice |
| Standing decisions | decided decision records |
| What you always check | rubrics you attach to cards, reports you rejected |

When evidence disappears (a memory forgotten, a decision reviewed), it proposes taking the line back. You approve or
reject each one, and the change log is append-only.

Approved preference lines decide which preferences always reach the prompt (instead of "the newest few"). Writers and
verifiers see the whole approved model. It's also written to your vault as `owner-model.md`.

`kbos reflect` also reports **rubric health**: rubrics that keep catching the same miss (fix it upstream, with a
lesson or a better brief) and rubrics that never fail (do they still earn their place?). It never edits a rubric.

```bash
kbos reflect                    # propose, list what waits, rubric health
kbos reflect approve <id> …
kbos reflect show
```

MCP: `past_work` and `owner_model` (both read only).
