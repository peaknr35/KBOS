# factory/templates/ — copy, don't start blank

| Template | Copy to | For |
|---|---|---|
| `folder-CONTEXT.md` | `<any new folder>/CONTEXT.md` | Every new code or docs folder |
| `stage-CONTEXT.md` | `factory/workflows/<wf>/stages/NN-name/CONTEXT.md` | A new workflow stage |
| `agent-persona.yaml` | `factory/config/agents/<name>.yaml` | A custom agent persona |
| `eval-case.yaml` | `quality/evals/cases/<area>-<name>.yaml` | A new eval case |
| `workflow.md` | wherever you keep a repeated job (or a spec's notes) | Freezing one recurring conversation: input, steps, output, human check |
| `milestone-spec.md` | `history/milestones/M<n>-<slug>/spec.md` | A new milestone |

Fill every `<…>` placeholder. Delete sections that truly don't apply rather than leaving them empty.

Rule: every folder an agent might land in has a `CONTEXT.md`. Leaf folders that their parent's `CONTEXT.md`
maps file by file (milestone specs, test folders, stage folders, `app/web/src/*`) don't need their own.
