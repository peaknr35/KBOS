## Unreleased — Tests and eval cases are grouped, so agents find them fast

- **Unit tests live in six folders** by what they test: `memory/`, `knowledge/`, `runtime/`, `connect/`, `system/` and
  `repo/` under `quality/tests/unit/`. They used to be 131 files in one folder.
- **Eval cases live in five folders** by area: `memory/`, `knowledge/`, `learning/`, `runs/` and `system/` under
  `quality/evals/cases/`. `kbos eval run` finds them in every subfolder, so nothing changes when you run it.
- **Every busy folder guide now says how to work there**, including 15 rewritten by hand with the folder's real files,
  rules and its place in KBOS's feedback loops.
- Nothing behaves differently: the same 1,032 tests and 125 evals pass.

