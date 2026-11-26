# quality/tests/unit/system/ — tests for the base everything stands on: auth, storage, providers, privacy, security, install, update, doctor and the brain view

| File | Covers (`app/src/kbos/…`) |
|---|---|
| `test_providers.py` | `providers/`: wire formats, streaming, usage + cost, BYOK, privacy block |
| `test_auth.py` | `api/` auth: token, localhost exemption, tunnel domain without a token refused, public mode, log redaction |
| `test_storage.py` | `storage/`: migrations, read-only start while another process writes |
| `test_storage_remote.py` | `storage_remote/`: Telegram file storage (mocked) |
| `test_brain_item.py` | a clicked brain neuron opens the same item as the ordered list, which reads its index |
| `test_profile_pii.py` | masker round trip + streaming, profile block, competitor flag, cloud masking hides PII from the model, local not masked |
| `test_observability.py` | request id in response/usage/log file, `/metrics` owner-only, 429 + Retry-After, heavy bucket, prompt capture opt-in, eval gate |
| `test_provider_fallback.py` | error classes + cooldowns, auto fallback order, a task moves provider without spending an attempt, all-down fails clearly, chat falls back before the first token, an explicit provider never does |
| `test_update.py` | versions + changelog, folder and .zip updates that never touch `.env` / `data/` / `settings.toml`, the database copy, rollback, `--check` changes nothing |
| `test_brain_tree.py` | a brain of brains (M40): ids and breadcrumbs, the tree follows the folders, events know their brain, a folder's brain has the same numbers limited to its own, a parent hears its child, scoped neuron items |
| `test_security_audit_2026_11.py` | the doors `docs/operations/security-audit-2026-11.md` closed: WhatsApp allow-list empty = nobody, made-up tokens share one rate-limit bucket, `kbos serve --host` reaches the no-token refusal, the hard spend cap stops every paid call, restore test, unfinished backup copies |
| `test_security.py` | the security crew (M43): rules find planted problems and skip safe/reviewed ones, secrets masked in reports, variants, the probe refuses other hosts, every KBOS route needs a login |
| `test_brain_senses.py` | senses, nerves, learning, thinking (M41): real items or "nothing yet", nerves from shared terms, insights land in their brain, thinking off by default + local only + labelled |
| `test_durability.py` | atomic writes survive a crash, a timeout kills the process tree, output cap, signed links (no `?token=`) |
| `test_snapshot.py` | `api/snapshot.py`: exact while fast, background refresh once slow, survives a restart |
| `test_architecture.py` | M53: parts and import links, reasons only from ADRs/milestones, the map flags the unexplained |
| `test_bad_news_visible.py` | (see the file's docstring) |
| `test_brand.py` | (see the file's docstring) |
| `test_doctor_readonly.py` | (see the file's docstring) |
| `test_encryption.py` | (see the file's docstring) |
| `test_grants.py` | (see the file's docstring) |
| `test_install_checks.py` | (see the file's docstring) |
| `test_launch_check.py` | (see the file's docstring) |
| `test_migrate_safety.py` | (see the file's docstring) |
| `test_install_path.py` | `cli/install.py`, `cli/up.py`: setup runs before the server on a new copy, "new" = setup never finished, no-key install picks Ollama or the stub, a failed dashboard build is reported |
| `test_next_yes.py` | (see the file's docstring) |
| `test_onboard.py` | (see the file's docstring) |
| `test_privacy_erase.py` | (see the file's docstring) |
| `test_privacy_local.py` | (see the file's docstring) |
| `test_safety_nets.py` | (see the file's docstring) |
| `test_scoped_exceptions.py` | (see the file's docstring) |

## Work here (the contract)
- **Load:** this file, then the one test file for the code you change (the table says which).
- **Skip:** the other test groups (`../`); other files here unless the table points to them.
- **Process:**
    1. Write the test so it fails without the fix.
    2. After the fix passes, plant the bug back once: the test must go red. Then restore.
    3. Run this folder (`.venv/Scripts/python -m pytest -q quality/tests/unit/system`), then the whole suite before finishing.
- **Outputs:** a test file here, and its row in the table above.
- **Human check:** The owner reads the test's name and docstring: it says the behaviour in plain words.
- **System role:** part of the balancing loop on code quality (`../../CONTEXT.md`). It only runs when someone runs it.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/system`
