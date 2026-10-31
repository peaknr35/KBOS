# factory/templates/ — copy, don't start blank

| Template | Copy to | For |
|---|---|---|
| `folder-CONTEXT.md` | `<any new folder>/CONTEXT.md` | Every new code or docs folder |
| `stage-CONTEXT.md` | `factory/workflows/<wf>/stages/NN-name/CONTEXT.md` | A new workflow stage |
| `agent-persona.yaml` | `factory/config/agents/<name>.yaml` | A custom agent persona |
| `eval-case.yaml` | `quality/evals/cases/<area>-<name>.yaml` | A new eval case |
| `workflow.md` | wherever you keep a repeated job (or a spec's notes) | Freezing one recurring conversation: input, steps, output, human check |
| `milestone-spec.md` | `history/milestones/M<n>-<slug>/spec.md` | A new milestone |
| `vault/` | not copied by hand: `kbos wiki layout` fills it into your vault | The vault's router and folder contracts |
| `vocabulary/` | copy into any workspace | A business vocabulary without KBOS: glossary template, document frontmatter, the rules |
| `blueprint/` | copy into any workspace | A business-process blueprint without KBOS: problem, workflows, architecture, data model, decisions, and the prompts (M36) |
| `sop.md` | `kbos skill` / any workspace | A skill earned by three independent successes: when to use it, steps, constraints, what you check, provenance (M38) |
| `spec/` | not copied by hand: `kbos spec` starts from it | The default constitution of a spec: simplest thing first, small tasks, tests, security (M42) |
| `owner-model.md` | any workspace | The owner-model shape: preferences, voice, standing decisions, what you check, append-only change log (M38) |

Fill every `<…>` placeholder. Delete sections that truly don't apply rather than leaving them empty.

Rule: every folder an agent might land in has a `CONTEXT.md`. Leaf folders that their parent's `CONTEXT.md`
maps file by file (milestone specs, test folders, stage folders, `app/web/src/*`) don't need their own.
