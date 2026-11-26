# config/agents/ — personas

A persona is configuration, not code (ADR 0001): `name, role, description, provider, model, retrieval_profile,
allowed_tools, max_steps, instructions`. `role` must be one of director | researcher | coder | analyst | writer | verifier — the role
decides the stage and output schema; the persona decides voice, focus, model, and tools. For an expert lens on top of a
role (Code Reviewer, Growth Marketer…), use a specialist instead: `../specialists/`.

- Built-ins (`builtin: true`): director, researcher, coder, analyst, writer, verifier. Edit freely; don't delete.
- Custom: any other file, e.g. `academic-researcher.yaml`. Pick it per run (`kbos dispatch spec.md --persona academic-researcher`
  or the persona dropdown in the dashboard). The Agents screen writes files here.
- `alphaxiv-researcher.yaml`: research-paper worker on alphaXiv (`paper_*` tools); needs `ALPHAXIV_API_KEY` in `.env`.
- `allowed_tools` is checked again by Python against `../policies/permissions.yaml` and the privacy level.
  Special entries: `plugins` (every enabled plugin), `connectors` (every connector's tools), `<prefix>_*` (a family,
  e.g. `crm_*`). Computer tools (`computer_info`, `file_*`, `shell_run`, `open_path`) also need `[computer] access`.

## Work here (the contract)
- **Load:** this file, then the one file the task names.
- **Skip:** `../council/`, `../policies/`, `../review/`, `../security/` and the other sibling folders; anything this guide doesn't name.
- **Process:**
    1. Copy the nearest existing file as the starting point; keep its shape.
    2. No secrets here: name the env var; the value lives in `.env`.
    3. Run `kbos doctor` (and the eval or test this guide names), and read the rows for what you changed.
- **Outputs:** one config, rule or stage file.
- **Human check:** The owner reads the changed file and the doctor row: the system now behaves as the file says.
