# quality/tests/unit/connect/ — tests for how AI tools and other systems plug in: MCP, connectors, harness setup, the plugin, the phone

| File | Covers (`app/src/kbos/…`) |
|---|---|
| `test_native_connectors.py` | `connectors/gmail.py` (mocked Gmail API: quotes/HTML stripped, login mail skipped + removed, historyId/account watermarks, privacy local) and `claude_code.py` (sample jsonl: trimming, re-read only on change, retention hint) |
| `test_connectors.py` | `connectors/` against a real stdio server (`fake_mcp_server.py`): discovery + approval flags, calls, env keys, gates, sync, Claude import without secrets |
| `test_computer.py` | `computer/`: profile skips private places, scan, suggest, access levels, command allow/deny, files stay inside synced folders, owner-only API |
| `test_notebooklm.py` | the preset's allowlist hides tools, only vouched reads run alone, `read_only` is what lets a tool sync, setup steps when not installed, notebooks → sources sync (unchanged skipped, the cap), ask, Studio into `data/notebooklm/` + the vault (`fake_notebooklm_server.py`) |
| `test_mcp_bridge_memory.py` | the stdio MCP bridge (one per AI window) doesn't warm the search vectors, frees them after 10 idle minutes, and exits when its window closes |
| `test_remote_auth.py` | the phone door: owner login + tailnet host on the remote port only; the main port unchanged; off by default; `[remote]` saved into settings.toml |
| `test_mcp.py` | `mcp/`: tool list, fast start |
| `fake_mcp_server.py` | (see the file's docstring) |
| `fake_notebooklm_server.py` | (see the file's docstring) |
| `test_claude_plugin.py` | (see the file's docstring) |
| `test_folder_scope.py` | (see the file's docstring) |
| `test_harness_connect.py` | (see the file's docstring) |
| `test_mcp_writer.py` | (see the file's docstring) |
| `test_phone.py` | (see the file's docstring) |

## Work here (the contract)
- **Load:** this file, then the one test file for the code you change (the table says which).
- **Skip:** the other test groups (`../`); other files here unless the table points to them.
- **Process:**
    1. Write the test so it fails without the fix.
    2. After the fix passes, plant the bug back once: the test must go red. Then restore.
    3. Run this folder (`.venv/Scripts/python -m pytest -q quality/tests/unit/connect`), then the whole suite before finishing.
- **Outputs:** a test file here, and its row in the table above.
- **Human check:** The owner reads the test's name and docstring: it says the behaviour in plain words.
- **System role:** part of the balancing loop on code quality (`../../CONTEXT.md`). It only runs when someone runs it.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/connect`
