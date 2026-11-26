# app/src/kbos/security/ — the security crew (M43)

## Purpose
Find security problems before anyone else does: a static audit of any project folder (after Trail of Bits' audit
skills) and a safe probe of your own running KBOS (after Strix: attack it, prove each finding).

## File map
| File | Owns |
|---|---|
| `audit.py` | `load_rules` (factory/config/security/rules.yaml), `scan`, `mask`, `shape` + `variants` (find every copy of a finding), `triage` (local model only), `report` → `data/runs/sec_<id>/security.{md,json}`, `last_report` (doctor) |
| `launch.py` | the launch check (M65): `check(folder, answers)` (signs in the code, the privacy policy against what the app collects, a delete path, platforms, the static audit), `render`, `report` → `data/runs/launch_<id>/launch.md`, answers in `data/launch/<project>.yaml` |
| `probe.py` | `local_only` (refuses any host but this computer), `api_routes` (every route + whether it needs a login), `static_findings`, `live_findings` (GET only), `probe` |

## Inputs → outputs
Reads a folder (skips `.git`, `node_modules`, `.venv`, `data`, `references-private`, `_archive`, `KB OS`) or the
running server. Writes one report folder per run under `data/runs/`. Called by `kbos secure audit|probe` (cli/main.py),
MCP `security_audit`, `kbos doctor` (last report's open highs).

## Rules
- Secrets are masked (first 4 characters) before anything is printed, saved or sent to a model.
- The probe never leaves 127.0.0.1 / localhost / ::1, never sends POST/PUT/PATCH/DELETE, never prints a response body.
- Triage uses `brains.reflect.local_provider`: never a cloud model, whatever the privacy level.
- A line with `kbos: allow <rule-id>` is a reviewed exception and is skipped.
- Rules live in `factory/config/security/rules.yaml`, not in code.

## Work here (the contract)
- **Load:** this file, then `audit.py` (static rules), `probe.py` (the live, local-only probe) or `launch.py` (the launch check).
- **Skip:** `factory/config/security/rules.yaml` unless adding a rule; report folders under `data/runs/`.
- **Process:**
    1. A new check is a rule in `factory/config/security/rules.yaml`, not code.
    2. The probe stays on this computer and uses GET only; secrets are masked before anything is printed, saved or sent.
    3. Run Verify, then `kbos secure audit app` on this repo.
- **Outputs:** a rule or one function, plus a test.
- **Human check:** The owner reads the last report's open highs in `kbos doctor`, and confirms nothing in the report shows a full secret.
- **System role:** A sensor for security debt. It runs only when someone runs it (`kbos secure …`), and doctor shows the last report's open highs: a manual balancing loop with a delay as long as the gap between runs.

## Verify
`.venv/Scripts/python -m pytest -q quality/tests/unit/system/test_security.py` · live: `kbos secure audit app` · `kbos secure probe`
