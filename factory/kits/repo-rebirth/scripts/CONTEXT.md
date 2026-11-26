# factory/kits/repo-rebirth/scripts/ — part of `repo-rebirth`

Supporting files for the `repo-rebirth` tool. Its `SKILL.md` says when each is read; nothing here runs on its own.

What's here:
- `clean_room_cert.py`
- `contrast_check.py`
- `copy_detect.py`
- `fetch_app.py`
- `fetch_repo.py`
- `guardrails.py`
- `icm.py`
- `icm_audit.py`
- `icm_build.py`
- `icm_pack.py`
- `icm_serve.py`
- `ip_risk.py`
- `ledger.py`
- `license_compat.py`
- `listing_lint.py`
- `parity_score.py`
- `preflight.py`
- `prompt_score.py`
- `quick_prompt.py`
- `rebrand_sweep.py`
- `recon_map.py`
- `repo_facts.py`
- `rev_asar.py`
- `rev_code.py`
- `rev_history.py`
- `rev_investigate.py`
- `rev_mcp.py`
- `rev_native.py`
- `rev_report.py`
- `rev_setup.py`
- `rev_targets.py`
- `reviews_mine.py`
- `rrs.py`
- `sbom.py`
- `scan_repo.py`
- `spec_lint.py`
- `tokens_extract.py`
- `verify_diff.py`

Shipped with KBOS: see `factory/kits/CONTEXT.md`. Change the tool here, then rebuild the plugin.

## Work here (the contract)
- **Load:** this file, then the kit's own `SKILL.md` or `START-HERE.md`, which says when each file here is read.
- **Skip:** `../_config/`, `../setup/`, `../shared/`, `../stages/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Change the kit here (the source), keeping stand-in names only.
    2. Rebuild the plugin: `kbos connect claude-code --plugin`.
    3. Run the kit's own example once.
- **Outputs:** one changed kit file; run outputs never go here (copy the kit out first).
- **Human check:** The owner runs the kit's example and stops at each review point it names.
