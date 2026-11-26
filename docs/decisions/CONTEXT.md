# docs/decisions/ — architecture decision records

One file per decision: `NNNN-short-title.md` with frontmatter `id, status (proposed|accepted|superseded), date`.
Sections: Context · Decision · Consequences. Never edit an accepted ADR's decision — write a new one that
supersedes it and set the old one's `status: superseded`.

| ADR | Decision |
|---|---|
| 0001 | Small durable runtime organized with ICM; director + 3 workers; SQLite source of truth |
| 0002 | Providers over raw HTTP (httpx), two wire formats; no vendor SDKs |
| 0003 | Personal vs public (BYOK) modes; public mode is stateless |
| 0004 | Jev "Judge" subagent makes narrow calibrated decisions; LLMs keep the writing |
| 0005 | (proposed) Teams and clients: one SQLite database per tenant, a person behind every call, several processes + read replicas on one host |
| 0010 | (proposed) Keep what's true and guard it instead of remembering everything: the eight principles in `../principles.md`; the change guard gated on a hand test |
| 0009 | The trust benchmark: one system-neutral test set, graded by code, held-out score reported, cases never edited after a run |
| 0006 | Memory as an explicit cognitive loop: one folder per kind of memory, append-only episodes, outcome-gated learning, abstaining recall, lessons need evidence + a test + approval, failure attribution, training last |

## Work here (the contract)
- **Load:** this file, then the one page the task names.
- **Skip:** `../architecture/`, `../assets/`, `../business/`, `../concepts/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Write for the user: what changes for them, in plain words, with the exact command.
    2. One home per fact: link to the page that owns it, don't copy it.
    3. Run `.venv/Scripts/python -m pytest -q quality/tests/unit/repo/test_docs_commands.py` (every `kbos` command named must exist) and `python ops/scripts/check_icm.py` (links resolve).
- **Outputs:** one page, and its row in this guide.
- **Human check:** The owner follows the page once, as written, and gets the result it promises.
