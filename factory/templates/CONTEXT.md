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
| `next-yes/` | not copied by hand: `kbos install` (or the first `kbos pitch`) fills `data/next-yes/` | Your proof folder: me, work records with labeled claims, evidence log, people, opportunities; pitches go to `outputs/` (M55). Its subfolders: `work/`, `evidence/`, `people/`, `opportunities/`. `answers.example.yaml`: sample setup-interview answers for `kbos install --answers` |
| `troubleshooting/` | `_template.yaml` → `data/playbooks/<id>.yaml` | A guided troubleshooting playbook: checks that rule causes in and out, causes with a confirming check and fixes (M58). `no-hot-water.yaml` is a made-up demo `kbos troubleshoot` ships with |
| `data-CONTEXT.md` | not copied by hand: `kbos install` writes it to `data/CONTEXT.md` when missing | What your private `data/` folder holds and what agents may read |
| `owner-model.md` | any workspace | The owner-model shape: preferences, voice, standing decisions, what you check, append-only change log (M38) |

Fill every `<…>` placeholder. Delete sections that truly don't apply rather than leaving them empty.

Rule: every folder an agent might land in has a `CONTEXT.md`. Leaf folders that their parent's `CONTEXT.md`
maps file by file (milestone specs, test folders, stage folders, `app/web/src/*`) don't need their own.
