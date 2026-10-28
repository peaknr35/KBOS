# docs/ — for people and agents who use or change KBOS

## Start
| File / folder | For |
|---|---|
| `START-HERE.md` | what KBOS is, the 5-minute path, where to go next (humans and agents) |
| `setup.md` | install, guided `kbos install`, where settings live, Docker, manual setup |
| `connect/` | plug KBOS into Claude Code/Desktop, Cursor, Windsurf, Codex, OpenAI-style apps, your own code |
| `concepts/` | how knowledge, memory, trust and claims, the brain, the wiki and research work |
| `operations/` | sync and nightly jobs, backups, Telegram storage, troubleshooting |

## Design (why it's built this way)
| File / folder | Answers |
|---|---|
| `under-the-hood.md` | how it really works, file by file: ingest, answers, memory (admission, recall, synapses, claims, sleep), runs, Jev, safety; how to explain it |
| `architecture.md` | layers, components, dependency rules, request flow |
| `runtime.md` | turn loop, statuses vs stages, leases, recovery, SSE replay |
| `data-model.md` | every SQLite table, who owns it, retention |
| `security.md` | modes (personal/public), privacy levels, secrets, sandbox, threat model |
| `decisions/` | ADRs `NNNN-title.md`; one decision each, never rewritten (supersede instead) |
| `references/` | original design doc, ICM design transcript, paper index, links to vendor docs |
| `assets/` | README screenshots, taken from a demo library of made-up notes |

## Rules
- One home per fact. If a rule is enforced in code, the doc links to the module; it does not restate constants.
- Changing a boundary? Write the ADR first, then the code.
- Read only the doc your task needs. Skip the rest.
