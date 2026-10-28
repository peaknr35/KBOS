# What a second brain is (and how KBOS climbs the ladder)

A second brain is a **context layer**: a structured place your AI reads before it acts. The value is in the
structure, not in how much is stored. A bucket of saved notes with nothing routing through it is a **graveyard**:
searchable, but barely better than the memory already built into chat tools.

KBOS takes that view throughout. Folders and `CONTEXT.md` files route by intent, memories carry their source and
trust, and every answer cites its passages. These pages explain the habits that keep it a context layer.

## Start from pain, not a plan
"I want a second brain" is the wrong start. Find the tedious job you keep redoing, capture one recurring
conversation about it, and freeze the smallest reusable piece of it as one file. Then do the next one. Several small
brains built around workflows beat one giant brain of everything, because the signal stays findable.

The self-audit, before you add folders or sync sources:
- **Value and friction.** Which work produces the most value? Which repeated step do you keep putting off? What did
  you have to explain again the last time you did it?
- **Shape.** For each job: what comes in, what you do with it, what comes out, and which tools you use at each step.
- **Where AI doesn't belong.** What should stay out of the loop, for sensitivity, accountability or trust? That
  answer belongs in your privacy levels and tool policies (`factory/config/policies/`).

Turn the answers into structure: the input gets a sync folder, the repeated steps become a workflow
(`factory/templates/workflow.md`), the reference that affects the next run becomes notes or decisions, and the
output gets a home.

## The layer ladder in KBOS
Each rung is the one below it, automated. Climb only when the rung below is repeating.

| Rung | What it is | In KBOS |
|---|---|---|
| 1. Copy and paste | You paste notes into a chat; memory is whatever the tool keeps | `kbos ask`, the chat screen: grounded answers from your notes, no setup beyond `kbos ingest` |
| 2. Skills | One small file freezes how you do a task | personas (`factory/config/agents/`), rubrics (`factory/rubrics/`), workflow files, the wiki schema |
| 3. Folders plus one agent | A structure you route through; you decide when it reads which files | research runs (`kbos dispatch`), MCP for any AI tool, sleep, decisions and claims that compound |

At rung 3 you are the human in the loop on purpose. KBOS drafts; you approve the spec, accept or revise the report,
confirm the decision. Humans are good at abstraction and at knowing what to ask, so the system is built to amplify
that, not to route around it.

## Scope the work, verify the work
With workers doing the lifting, the bottleneck moves to how well you define the task and how fast you check the
result. KBOS has a tool for each side:
- **Define.** `kbos dispatch` bounces a spec that has no testable `**Done when:**`, no `## Constraints`, no named
  questions, or more than one run's worth of work, and tells you what is missing. Specs drafted by `kbos brainstorm`
  pass already. Write tasks as if briefing a smart contractor who has never met you.
- **Verify before handback.** The verifier checks citations, reasoning and the done-state. A spec line
  `**Rubrics:** voice, principles` also grades the report against those files in `factory/rubrics/`, and a fail is
  repaired before you see it. `publish-safety` never fixes itself: a hold stops the run and asks you.
- **Comment, don't re-explain.** `kbos revise <run> "what to change"` (or answering a held report with what to
  change) rewrites the report from the same evidence and re-verifies it. The earlier version stays.
- **Grade anything.** `kbos grade <rubric> <file | run_id>`; the rubric file is the grading spec.

## Capture keeps the source; reference is reviewed
Keep the raw notes as they are (`kbos ingest`; corrections are separate memories with lineage). What you condense
from them, such as a recap, a decision or a claim, is a draft until a person checks it. A `**Deliverable:** recap` run follows
that rule. It separates decisions, actions, conditions and open questions, cites a source id for each, and never
invents an owner, date, timezone or consent. A changed decision gets a new dated record, never a silent overwrite
(see [decisions.md](decisions.md)).

Code: `app/src/kbos/runtime/` (`schemas.delegatable`, `rubrics.py`, `scheduler.revise_run`), `factory/rubrics/`.
