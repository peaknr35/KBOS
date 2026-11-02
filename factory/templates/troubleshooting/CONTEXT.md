# factory/templates/troubleshooting/ — playbooks for `kbos troubleshoot` (M58)

| File | For |
|---|---|
| `_template.yaml` | Copy to `data/playbooks/<id>.yaml` and fill in: checks (answers that support or rule out causes, a cost), causes (a confirming check, fixes). Files starting with `_` are never listed as playbooks |
| `no-hot-water.yaml` | A made-up demo (Harbor Plumbing): 7 checks, 5 causes. Used by the tests and evals; yours with the same id wins |

Validate with `kbos troubleshoot --check <id>`. Rules: `app/src/kbos/troubleshoot/CONTEXT.md`.
