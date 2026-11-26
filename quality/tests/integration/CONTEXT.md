# quality/tests/integration/ — whole paths, end to end

| File | Proves |
|---|---|
| `test_chat_api.py` | cited chat over SSE, abstention, archive, public mode stores nothing, `/healthz` answers while a chat is still searching |
| `test_pocket_capture.py` | the phone (M33): capture → note or memory, the share target redirects back, the pairing QR holds the address and no token |
| `test_board_brain.py` | board ↔ brain: card context from every system, spec carries deliverable/rubrics/context (no memory text), decision cards link records, Done → memory, sleep → review cards + stuck-card insights, brain view, teammate isolation |
| `test_board_flow.py` | card → run → Done → comment revises; `board_add` handoffs; MCP board tools; a board token opens only the board; WhatsApp `/task` `/agent` |
| `test_runtime.py` | full research run, spec approval, dead-worker recovery, budget, tool approvals, cancel, rubric repair, publish-safety hold, revise |
| `test_runs_api.py` | runs API, SSE replay, HTML CSP, research stream (BYOK), compare, brainstorm |
| `test_cli.py` | the terminal first path: install → ingest → ask → remember → today, plus dispatch (bounce, then pass)/worker/monitor |

Uses the offline `stub` provider: no keys, no network. Slower than unit tests; run before every commit.

## Work here (the contract)
- **Load:** this file, then the one test file next to the code you change.
- **Skip:** `../fixtures/`, `../unit/`; anything this guide doesn't name.
- **Process:**
    1. Write the test so it fails without the fix.
    2. After the fix passes, plant the bug back once: the test must go red. Then restore.
    3. Run the one file, then the whole suite (`.venv/Scripts/python -m pytest -q`) before finishing.
- **Outputs:** a test file beside its peers.
- **Human check:** The owner reads the test's name and docstring: it says the behaviour in plain words.
