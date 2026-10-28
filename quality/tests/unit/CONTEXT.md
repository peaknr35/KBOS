# quality/tests/unit/ — one file per subsystem

| File | Covers (`app/src/kbos/…`) |
|---|---|
| `test_providers.py` | `providers/`: wire formats, streaming, usage + cost, BYOK, privacy block |
| `test_auth.py` | `api/` auth: token, localhost exemption, tunnel domain without a token refused, public mode, log redaction |
| `test_budget.py` | `budget.py`: daily dollar/token cap pauses workers and resumes, free providers counted by tokens, Today line |
| `test_golden.py` | `evals/golden.py`: right document, facts, abstention on the real database, nothing archived, diff vs last run |
| `test_storage.py` | `storage/`: migrations, read-only start while another process writes |
| `test_storage_remote.py` | `storage_remote/`: Telegram file storage (mocked) |
| `test_knowledge.py` | `knowledge/`: ingest, collections, project labels, secret masking, evidence budget |
| `test_planner.py` | `knowledge/planner.py`: smart import plan (docs always, code budgeted, outside repos as reference) |
| `test_parallel_import.py` | big imports parse in worker processes with results identical to serial |
| `test_search_scale.py` | big-library search reads covering indexes, never passage rows, with results identical to the plain join |
| `test_knowledge_screen.py` | the Knowledge screen's newest-documents list: identical to the old query, reads the ingested_at index |
| `test_brain_item.py` | a clicked brain neuron opens the same item as the ordered list, which reads its index |
| `test_semantic.py` | optional embeddings fused into search + recall |
| `test_memory.py` | `memory/`: admission, Memory Echo, corrections, recall profiles, today |
| `test_claims.py` | `memory/claims.py`: trust, claims, releases, rollback, recheck |
| `test_importers.py` | `memory/importers.py`: Claude + Perplexity export import |
| `test_neuro.py` | `neuro/`: sleep, synapses, insights, neuromodulators |
| `test_jobs.py` | `jobs.py`: progress, one-at-a-time lock |
| `test_judge.py` | `judge/`: Jev questions + heuristic fallback |
| `test_tools.py` | `tools/`: calendar, sandbox, HTML sanitizing, SSRF guard, Docs, Notion, WhatsApp |
| `test_verifier_logic.py` | verifier reasoning check: logic/causal fail, assumptions pass and are written into the report |
| `test_delegatable.py` | `schemas.delegatable`: bare specs bounce with what's missing, drafted specs pass, `done_when`/`rubrics` round-trip |
| `test_rubrics.py` | `runtime/rubrics.py`: shipped rubrics load with output contracts, verifier block, `grade` |
| `test_connectors.py` | `connectors/` against a real stdio server (`fake_mcp_server.py`): discovery + approval flags, calls, env keys, gates, sync, Claude import without secrets |
| `test_computer.py` | `computer/`: profile skips private places, scan, suggest, access levels, command allow/deny, files stay inside synced folders, owner-only API |
| `test_board.py` | `board/`: seeded people, token hashing + revoke, moves, agent-ready + Next, bounce, one run per card, member/viewer limits, claim, card → spec |
| `test_decisions.py` | `memory/decisions.py`: records, review dates, sleep + briefing surface due ones once, outcome → linked memory, run drafts |
| `test_alphaxiv.py` | `tools/alphaxiv.py`: arguments mapped to alphaXiv tools, results as paper evidence, missing key, approval on save |
| `test_actions.py` | `tools/actions.py` + plugins: http, sheets, sqlite, approvals |
| `test_graphify.py` | `graphify/`: typed edges + provenance on a mixed fixture, skips, cache, explain/path/ask, `--infer`, MCP tools |
| `test_wiki.py` | `wiki/`: compile, lint, log |
| `test_mcp.py` | `mcp/`: tool list, fast start |
| `test_snapshot.py` | `api/snapshot.py`: exact while fast, background refresh once slow, survives a restart |
| `test_icm_structure.py` | the repo itself: every folder has a contract (`ops/scripts/check_icm.py`) |

Fixtures come from `../conftest.py`. Run one: `.venv/Scripts/python -m pytest -q quality/tests/unit/test_memory.py`
