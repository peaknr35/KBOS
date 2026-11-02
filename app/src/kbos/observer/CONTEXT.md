# app/src/kbos/observer/ — memory that watches the whole session (M67)

## Purpose
The session-start brief (M66) helps a Claude Code session begin; this helps later in the same session. A background
loop notices a change of topic (drift) or a loop (stall) and prepares one short offer; a per-prompt hook shows it, or
stays silent. It starts log-only and has to earn speaking.

## Start here
- `hook.py` — what runs on every prompt (`python -m kbos observe --for-hook`, Claude Code `UserPromptSubmit`)
- `daemon.py` — the background half, `observer_loop`, started in `kbos up` next to `proactive_loop`

## File map
| File | Owns |
|---|---|
| `__init__.py` | the folder's files (`active/`, `state/`, `offer_cache/`, `soak.jsonl`, `labels.jsonl`, `KILL`, `SPEAK`), atomic `write_json`, `log` (rotated past 2 MB), `status`, `label`, `speak` (50 labels, 70% useful) |
| `hook.py` | `config()` (settings.toml read by hand, like `session_brief`), `decide()` (note the turn; gates: fresh by turns and seconds, confidence floor, per-session cap, minimum gap, token ceiling), `render()`, `main()` (silent on any error) |
| `daemon.py` | `triggers()` (EWMA topic centroid; drift; stall with the correction guard; cooldown), `candidates()` (read-only: nearest memory vectors, else full-text words), `offers()` (Past fix / Analogous / Contradicts / Tangent, one from outside the session's project or nothing), `cycle()`, `observer_loop()` |

## Inputs → outputs
In: the hook's stdin JSON (`session_id`, `transcript_path`, `cwd`, `prompt`); the session transcript (read by byte
offset, user prompts only); memories and their vectors (read-only connection). Out: files under
`[paths] data_dir/observer/` only, and at most one `<evidence source="kbos-observer">` block printed per prompt.

## May depend on / must not
- May use: `session_brief` (settings path, project scope), `providers.embeddings` (daemon only), `memory.metamemory.admission.polarity`.
- Must not: import numpy, httpx, providers, memory or the CLI from `hook.py`; write the knowledge store; inject into a
  KBOS worker session (`KBOS_WORKER=1`, set by `runtime/claude_code.child_env`).

## Invariants
- The hook makes no model call, embedding or database query. Below any gate it prints nothing, not even "0 hits".
- Log-only until `kbos observer speak` succeeds; `kbos observer quiet` goes back. `KILL` in the folder stops both halves.
- The daemon opens SQLite read-only (`mode=ro`); like `session_brief`, this is the one read-only exception to "only
  `storage/` opens the database". An encrypted database falls back to the service connection, for reads only.
- An offer always includes something from outside the session's project; with nothing from elsewhere there is no offer.
- Per-turn logs go to `soak.jsonl`, never into memories.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/test_observer.py`

## Read next only if needed
- `docs/concepts/observer.md` — the idea in plain words
- `history/milestones/M67-ari-ideas/spec.md` — why it is built this way
Skip: `runtime/`, `knowledge/`
