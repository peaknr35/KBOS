# Troubleshooting

Run `kbos doctor` first: it checks every part and prints the fix (key names only, never values).

## Install and start
| Symptom | Fix |
|---|---|
| `python` not found | install Python 3.11+ and tick "Add to PATH", then rerun `START.bat` |
| "dashboard not built" | install Node.js 20+, then `cd app/web && npm install && npm run build` (or rerun `kbos up`) |
| Port 8787 already in use | `kbos up --restart` stops the old KBOS first; or set `KBOS_SERVER__PORT=9000` |
| Browser asks for a token / 401 | paste `KBOS_API_TOKEN` from `.env` into the prompt (Settings screen) |
| "KBOS is bound to … without KBOS_API_TOKEN" | you made KBOS reachable from other devices without a token; set `KBOS_API_TOKEN` in `.env` |

## Answers
| Symptom | Fix |
|---|---|
| "I don't have enough information" for things you know are in your files | check they're imported (Knowledge screen → search); `kbos sync --plan` shows why a file was skipped |
| Questions hang at "Searching your notes" on a big library | update KBOS: migration 0010 adds search indexes (built once, a few minutes on a slow disk). Check with `python ops/scripts/bench_search.py data/kbos.sqlite` |
| Answers mention someone else's project | it's reference material (other people's repos, `_archive/`); it's labelled, and `github_owners` controls it |
| Provider error 401/429 | wrong or exhausted key in `.env`; switch model in the picker or `[models] default` |

## MCP
| Symptom | Fix |
|---|---|
| Claude says the kbos server timed out or failed to connect | run `kbos doctor` (the MCP line shows start-up time). Then reconnect in Claude Code with `/mcp`, or restart Claude Desktop. The bridge starts in 1–2 s, even during a sync |
| Tools missing | check the command path in your MCP config points at `.venv/Scripts/kbos.exe` (macOS/Linux `.venv/bin/kbos`) with argument `mcp` |
| `dispatch` starts a run that never moves | research needs a worker: keep `kbos up` running |

## Background jobs
| Symptom | Fix |
|---|---|
| A job says it's waiting | another job holds the lock (Jobs screen shows which); it starts when that one ends |
| A job shows "stopped" | its process ended (closed window, reboot). Run it again; imports skip what's already done |
| Sync is slow on a huge drive | add folders you never need to `sync_exclude` ([sync.md](sync.md)) |

## Semantic search (Ollama)
| Symptom | Fix |
|---|---|
| doctor: embeddings fail, or Ollama errors mention a missing `llama-server` | reinstall Ollama from ollama.com, then `ollama pull nomic-embed-text`, then `kbos embed` |
| You don't want embeddings | leave `[models] embedding = ""`; keyword search works on its own |

## Still stuck
A stuck or failed research run: `factory/playbooks/recover-run.md`. Logs: the `START.bat` window, `data/logs/`.
