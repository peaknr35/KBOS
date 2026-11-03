# Add-ons: what KBOS Slim Core leaves off (M68)

A fresh install is **KBOS Slim Core**: what makes KBOS worth trusting, and nothing that hides it.

| Core (always on) | What it is |
|---|---|
| Memory | remember, recall, `--as-of`: what was true when, with a source, a date and a trust level |
| Review inbox | what other tools, documents and agents propose waits for you; secret-revealing instructions are quarantined |
| Still true? | facts you haven't confirmed in six months are asked about, never dropped |
| Provenance | `kbos memory why <id>`, lineage, claims you approve and can roll back |
| Cited answers | your notes, PDFs, Word docs and Notion, answered with `[S1]` sources, or "not in your documents" |
| MCP and `/v1` | the same memory for Claude, Cursor, VS Code, Codex and any OpenAI-style app |
| Export | `kbos memory export`: everything, with sources and history, as Markdown or JSON |
| Proof | `kbos acceptance`, `kbos eval run`, `kbos trustbench` |

## The add-ons
Each is **off by default and frozen until 2027-01-30**: no new features while the pre-sale gate runs. Their code
and tests stay; turning one on is one line in `settings.toml`:

```toml
[features]
addons = ["crew", "wiki"]      # or ["all"]
```

| Add-on | What it turns on | Concept doc |
|---|---|---|
| `crew` | the research crew: director, workers, runs, `kbos dispatch`, the agents catalog | [research.md](research.md) |
| `council` | advisors argue a decision over three rounds, then a scored verdict | [../under-the-hood.md](../under-the-hood.md) |
| `board` | the shared board for people and agents | [board.md](board.md) |
| `loop` | the KBOS Loop, saved teams, Station, schedules, the daily log | [../under-the-hood.md](../under-the-hood.md) |
| `wiki` | the LLM-compiled wiki of your projects | [wiki.md](wiki.md) |
| `voice` | talk to KBOS, the wake word (`kbos listen`), Telegram voice notes | [voice.md](voice.md) |
| `brain` | the live brain canvas, the 71 brains, brain-cell gauges, background reflection | [brain.md](brain.md), [brain-of-brains.md](brain-of-brains.md) |
| `graph` | the code graph (`kbos graphify`, `kbos graph`) | [graph.md](graph.md) |
| `contextlab` | Context Lab: which context works, measured | [context-lab.md](context-lab.md) |
| `whatsapp` | WhatsApp replies | [../connect/CONTEXT.md](../connect/CONTEXT.md) |
| `telegram` | phone alerts and encrypted Telegram backups | [proactive.md](proactive.md) |

## What "off" means
- Its API routes answer 404, its background loop doesn't start, its MCP tools aren't listed.
- Its dashboard screens are hidden; its CLI commands are hidden from `kbos --help` and, when run, say how to turn it on.
- Memory consolidation (sleep), knowledge import and the review inbox are core: they are never switched off.

## Why
Buyers noticed in five minutes that KBOS did too much. The part that works (0 of 25 planted instructions admitted,
every fact with a source) was buried under seven other subsystems. See
[decisions/0010-slim-core-presale-freeze.md](../decisions/0010-slim-core-presale-freeze.md).

Code: `app/src/kbos/features.py` (the list above), `quality/tests/unit/test_slim_core.py` (what "off" means, tested).
