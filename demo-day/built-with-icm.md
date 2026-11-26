# Built with ICM: the Lyceum lessons, and where each shows up in KBOS

KBOS was built the way the course teaches: the folder structure is the agent architecture (the Interpretable Context
Methodology). This page pairs a lesson with the place in this repo that applies it.

| Lesson | What it said | Where KBOS applies it |
|---|---|---|
| **ICM: one folder, one job, and a contract in each** | every folder states its purpose, what to load, what to skip, its process and its human check | every folder has a `CONTEXT.md` with a "Work here" contract; `python ops/scripts/check_icm.py` fails if one is missing ([example](../app/src/kbos/guard/CONTEXT.md)) |
| **ICM: a small entry file that only routes** | the root answers "where am I, where do I go" and holds no content | [`AGENTS.md`](../AGENTS.md) and [`CONTEXT.md`](../CONTEXT.md) route by intent; content lives in the folders |
| **ICM: factory vs product** | stable rules apart from what each run makes | [`factory/`](../factory/CONTEXT.md) (settings, personas, policies, templates) vs `data/runs/<run-id>/` (each run's output, never in git) |
| **Session 3: name who receives it** | find one task where you can name who receives it | the [receiver](receiver-and-evidence.md) is named, and every milestone spec names who it serves ([`history/`](../history/CONTEXT.md)) |
| **Session 3: turn a fuzzy idea into stages; circle where the hours go** | stages first, then the slow step | the [flow on one page](flow-on-one-page.md); the slow step (finding the right fact) is where the trust gate and retrieval live |
| **Session 3: who touches the data decides where it lives** | words in files, numbers in tables | memory and knowledge in one database (many writers, strict rules); specs, contracts and docs as Markdown (people read and edit them) |
| **Session 3: the structure matters less than the sentences inside it** | one sentence off spoils everything after it | the trust gate exists because one wrong stored fact poisons every later answer; contracts are short and specific |
| **Session 4: your AI can only use what it can reach** | put your information where an AI can read it | one memory every AI tool reaches over MCP or the OpenAI-style API ([connect](../docs/connect/CONTEXT.md)) |
| **Session 4: three layers: the data, a map of the data, the work** | a map is one short page | KBOS builds that map for every folder it imports: a router and a guide per folder ([M75](../history/milestones/M75-icm-on-ingest/spec.md)) |
| **Session 4: test it with a fresh AI from its place** | a new chat opens the folder with only that access | the walk test: a fresh agent finds things through `AGENTS.md` → one `CONTEXT.md` → the file; MCP tool `icm_map` hands an AI the router |
| **Session 5: everyone leaves with their flow on one page** | one page that shows the whole flow | [flow on one page](flow-on-one-page.md) and [`flow.svg`](flow.svg) |
| **Sessions 7–8: the business has to own its workflows** | workflows that live in one employee's chats leave with them | one memory per company that outlives any one tool or person; decisions, people and what's owed are records, not chat history |
| **Sessions 7–8: a real ask to a named receiver** | a demo you've done for yourself, then a short pilot | the [ask](the-ask.md): a free 2-week pilot, measured on the owner's slowest recurring question |
| **Session 9: stand-in data; evidence it works** | show made-up data unless the owner agrees in writing | the [trust demo](try-it.md) and every screenshot use made-up data; evidence is measured, with its weak spot published |
