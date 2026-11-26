# The five written answers, about KBOS

Session 9 lists five things the exam asks about your own build. These are KBOS's answers, with the evidence in this
repo.

## 1. Why each step sits where it does
Import comes first and is **code, not a model**: the planner decides what is worth reading (documents in full, code up
to a budget per project, other people's repos as reference only, junk and duplicates never), and the ICM map gives
every file a role before anything is searched. The **trust gate** sits right after import and before storage, because
a wrong fact that gets stored is read again on every later turn: it is cheaper to stop it at the door than to clean it
out later. **Storage** comes next, one SQLite file, because facts need a source, a date, a trust level and history,
which loose files can't enforce. **Retrieval** sits last and picks its tool by the question (keyword, meaning or linked
records), so the AI reads less, not more. The **guard** sits outside the flow, in front of every AI action, because
it protects the machine, not the memory. Evidence: `docs/architecture.md`, `app/src/kbos/knowledge/planner.py`,
`app/src/kbos/memory/metamemory/admission.py`.

## 2. What stays human
Three things never happen without me. **What becomes true**: anything another AI tool, a document, an email or a
transcript says is only a proposal until I approve it (`kbos memory review`); my own words replace old facts, and the
old value is kept as history. **Moving my files**: KBOS maps a messy folder and proposes moves, but nothing moves
until I approve that folder's group (`kbos icm apply`), and `kbos icm undo` reverses it. **Anything that leaves**:
KBOS drafts emails and replies as files and never sends, books or pays. The model writes and proposes; code and I
decide. Evidence: `memory/semantic/store.py` (`_admit`), `knowledge/icm.py`, `world/email.py` (a test fails if
anything there imports a mail sender).

## 3. Where the data lives
On my computer. All of KBOS's knowledge and memory is **one SQLite file** in a data folder git never commits, and it
can be encrypted. My source folders stay where they are; KBOS keeps a map and the extracted text. **Each company I
work with gets its own workspace and its own database**, not a label in a shared one, so one wrong search can't pull a
client's people into another client's answer; the guard also blocks an AI working in one company's folder from
reading a sibling's. The privacy level decides what may leave the machine; at its strictest, only local models run.
Everything exports to plain Markdown or JSON any time. Evidence: `docs/data-model.md`, `app/src/kbos/paths.py`,
`app/src/kbos/guard/`.

## 4. How I know it works
I measure it rather than assert it. **The trust benchmark** has 112 cases in five kinds, a third held out and never
used for tuning, graded by code: KBOS scores 81% held-out against 39% for a memory that keeps everything, and keeps out
8 of 8 planted instructions against none. **Over 1,300 automated tests and 126 evals** run on every change. In
November three independent reviewers looked for bugs and reproduced 24; each was fixed behind a test that failed on the
old code, then checked by a reviewer who never saw how. And I use it daily: 830 memories recorded and about 63,000
documents imported in the first three weeks. Its weak spot is published too: stale facts, 3 of 8. Evidence:
`docs/benchmark.md`, `quality/`, `history/milestones/M74-bug-sweep/spec.md`.

## 5. The story: from Session 1 to today
> **Draft from the repository's history. Rewrite it in your own words; the exam fails answers that could describe
> anyone's build.** `[What you set out to build at Session 1, in one sentence]`

The first commit, on 24 October, was an ICM structure before any code: folders with contracts, a references shelf
and playbooks. The early KBOS was a "second brain": ask your notes, get cited answers, remember things. **Turning point
one:** keeping everything is the problem, not the goal. A memory that stores every sentence also stores every wrong
fact and every planted instruction, so the core became the trust gate: who said it decides what it can change.
**Turning point two:** claims have to be measured, so I built the trust benchmark, held out a third of it, and
published the weak spot instead of hiding it. **Turning point three:** structure is the product. Every folder now has
a work contract (Session 3's "the structure matters less than the sentences inside it"), KBOS applies ICM to every
folder it imports, and each company gets its own workspace, because a business has to own its workflows when people
leave. 173 commits and 75 milestones later, KBOS is the memory every AI tool I use shares.
