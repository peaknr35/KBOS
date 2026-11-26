## Unreleased — Guided troubleshooting (M58)

- **`kbos troubleshoot`** walks a playbook for "something's wrong" questions: each check rules causes in or out, the
  cheapest useful check comes next, and a cause is named only when it's the only one left and confirmed. Otherwise you
  get the one check that would settle it. Contradicting readings stop it, and when nothing fits it hands the problem to
  a person. Fixes are "fixes to try", never "proven".
- Write your own from `factory/templates/troubleshooting/_template.yaml` into `data/playbooks/`
  (`kbos troubleshoot --check` validates it). A made-up demo, `no-hot-water`, ships with KBOS. Chat shows a hint when
  a playbook fits; other AI tools can walk it over MCP.

