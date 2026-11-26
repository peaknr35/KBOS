# factory/templates/troubleshooting/ — playbooks for `kbos troubleshoot` (M58)

| File | For |
|---|---|
| `_template.yaml` | Copy to `data/playbooks/<id>.yaml` and fill in: checks (answers that support or rule out causes, a cost), causes (a confirming check, fixes). Files starting with `_` are never listed as playbooks |
| `no-hot-water.yaml` | A made-up demo (Harbor Plumbing): 7 checks, 5 causes. Used by the tests and evals; yours with the same id wins |

Validate with `kbos troubleshoot --check <id>`. Rules: `app/src/kbos/troubleshoot/CONTEXT.md`.

## Work here (the contract)
- **Load:** this file, then the one template you will copy.
- **Skip:** `../blueprint/`, `../next-yes/`, `../spec/`, `../vault/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Copy the template to where the new thing lives; never fill a template in place.
    2. Changing a template changes every future copy: check one existing copy still makes sense.
    3. Run `python ops/scripts/check_icm.py`.
- **Outputs:** a copy somewhere else (or one improved template).
- **Human check:** The owner opens one fresh copy: every placeholder is obvious, and nothing personal is in the template.
