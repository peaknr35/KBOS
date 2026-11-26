# tests/ — proof that each subsystem works

Run all: `.venv/Scripts/python -m pytest -q` (Windows) or `make test`. No network, no keys: providers use
`httpx.MockTransport` (see `conftest.Recorder`) or the offline `stub` provider.

| File | Covers |
|---|---|
| `unit/test_providers.py` | model connections: OpenAI/Kimi/Anthropic wire formats, streaming, usage + cost, errors, BYOK key resolution, privacy block |
| `unit/test_auth.py` | personal token, localhost exemption, refusal to start exposed, public mode, log redaction |
| `unit/test_storage.py` | migrations |
| `unit/test_capsules.py` / `unit/test_receipt_hook.py` / `unit/test_portability.py` | context capsules (M68): save, versions, labels, escaping, CTP against `fixtures/ctp/`, shares, promote; the Stop-hook receipt; the portability harness |
| `fixtures/` | outside files tests check against (`ctp/`: the CTP 0.1 schema, MIT) |
| `unit/test_knowledge.py` | Obsidian ingest, idempotency, secret masking, evidence budget + injection flags |
| `unit/test_memory.py` | admission policy, Memory Echo, conflicts, corrections + lineage, recall profiles/budget, today |
| `unit/test_tools.py` | calendar idempotency, sandbox client, HTML sanitizing, SSRF guard, Docs export, Notion, WhatsApp |
| `integration/test_chat_api.py` | cited chat over SSE, abstention, archive, public mode stores nothing |
| `unit/test_connectors.py` / `unit/test_computer.py` | connectors (real stdio MCP fixture) and this computer's access levels |
| `integration/test_board_brain.py` | the board wired into memory, knowledge, decisions, sleep and the brain view |
| `integration/test_board_flow.py` | shared board end to end, board tokens, WhatsApp capture |
| `integration/test_runtime.py` | full run, spec approval, dead-worker recovery, budget, tool gates + approvals, cancel, stateless stream, rubrics, revise |
| `integration/test_runs_api.py` | runs API, SSE replay, HTML CSP, research stream (BYOK), compare, brainstorm |
| `integration/test_cli.py` | terminal first path + dispatch/worker/monitor |

Fixtures: `conftest.make_settings(tmp_path, **overrides)` builds isolated settings; `services` fixture = fresh DB per test.
Add a test next to its peers whenever you change behavior; reproduce a bug in a test before fixing it.

## Work here (the contract)
- **Load:** this file, then the one test file next to the code you change.
- **Skip:** `fixtures/` unless the test uses them; other subsystems' tests.
- **Process:**
    1. Reproduce the bug in a test first, and see it fail.
    2. Plant the bug back once the fix works: the test must go red, then put the fix back (a test that never failed proves nothing).
    3. Run the one file, then the whole suite before you finish.
- **Outputs:** a test file next to its peers.
- **Human check:** The owner checks that each new test names the behaviour in plain words, and that the suite passes before anything is committed.
- **System role:** The system's balancing loop on code quality. It only runs when someone runs it: there's no git remote, so CI never runs.
