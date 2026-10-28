# config/agents/ — personas

A persona is configuration, not code (ADR 0001): `name, role, description, provider, model, retrieval_profile,
allowed_tools, max_steps, instructions`. `role` must be one of director | researcher | writer | verifier — the role
decides the stage and output schema; the persona decides voice, focus, model, and tools.

- Built-ins (`builtin: true`): director, researcher, writer, verifier. Edit freely; don't delete.
- Custom: any other file, e.g. `academic-researcher.yaml`. Pick it per run (`kbos dispatch spec.md --persona academic-researcher`
  or the persona dropdown in the dashboard). The Agents screen writes files here.
- `alphaxiv-researcher.yaml`: research-paper worker on alphaXiv (`paper_*` tools); needs `ALPHAXIV_API_KEY` in `.env`.
- `allowed_tools` is checked again by Python against `../policies/permissions.yaml` and the privacy level.
  Special entries: `plugins` (every enabled plugin), `connectors` (every connector's tools), `<prefix>_*` (a family,
  e.g. `crm_*`). Computer tools (`computer_info`, `file_*`, `shell_run`, `open_path`) also need `[computer] access`.
